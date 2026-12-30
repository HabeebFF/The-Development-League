"""Reach points, the checks against bought numbers, and each platform's prize pot.

Points per post (staff settings, Habeeb 2026-12-20): view 0.5, like 5, comment 10, share or
save 10. A post's numbers count for its first 7 days, then freeze. Against bought numbers:
- comments count for at most 3% of the post's views, and so do shares + saves;
- Instagram comments are read one by one: one per account per post, 3+ words, not filler or
  emoji-only, not a copy of a comment on another TDL post, not from the poster or anyone with
  a registered TDL handle;
- a post counts for at most 5x its account's normal (the median of its last 10 posts) unless
  staff clear it; flagged posts count at the normal until checked, confirmed fakes count 0;
- one account brings at most 5% of a platform's points in a Road, one team at most 15%.
Each platform fills its own pot: naira = points / points_per_naira, up to the pot cap (₦750k),
rounded down to ₦10,000. A platform with no connected accounts falls back to ₦1,000 an
approved post.
"""

from __future__ import annotations

import datetime as dt
import re
import statistics
from collections import defaultdict
from decimal import Decimal

from django.utils import timezone

from .models import Platform, PostSnapshot, SocialHandle, SocialPost, SocialSettings

COUNT_DAYS = 7
RATIO_CAP = Decimal("0.03")
POST_CAP_TIMES = 5
ACCOUNT_SHARE = Decimal("0.05")
TEAM_SHARE = Decimal("0.15")
FILLER = {"nice", "first", "wow", "fire", "lit", "gg", "ok", "cool", "great", "love", "lol"}
F = SocialPost.Flag


# -- comments ------------------------------------------------------------------------------------


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", text.lower())).strip()


def good_comments(comments: list[dict], poster: str, tdl_handles: set[str],
                  seen_elsewhere: set[str]) -> int:  # fmt: skip
    """How many of a post's Instagram comments count."""
    who: set[str] = set()
    n = 0
    for c in comments:
        user = (c.get("username") or "").lower()
        if not user or user in who or user == poster or user in tdl_handles:
            continue
        words = _norm(c.get("text") or "").split()
        if len(words) < 3 or all(w in FILLER for w in words):
            continue
        if " ".join(words) in seen_elsewhere:
            continue
        who.add(user)
        n += 1
    return n


def burst(times: list[str], window_min: int = 10, share: float = 0.6, least: int = 20) -> bool:
    """Most comments arrived within a few minutes of each other."""
    stamps = sorted(dt.datetime.fromisoformat(t.replace("+0000", "+00:00")) for t in times if t)
    if len(stamps) < least:
        return False
    need = int(len(stamps) * share)
    j = 0
    for i in range(len(stamps)):
        while stamps[i] - stamps[j] > dt.timedelta(minutes=window_min):
            j += 1
        if i - j + 1 >= need:
            return True
    return False


# -- points per post -----------------------------------------------------------------------------


def counted_snapshot(post: SocialPost, counts_until: dt.date | None = None) -> PostSnapshot | None:
    """The latest snapshot inside the post's first 7 days (all of them if no posting time),
    and not after the month's last counting day."""
    rows = post.snapshots.all()
    if post.posted_at:
        rows = rows.filter(taken_at__lte=post.posted_at + dt.timedelta(days=COUNT_DAYS, hours=12))
    if counts_until is not None:
        from apps.scrims.services import local_tz

        # The 06:00 pull on the day after still reads the last day's numbers.
        end = dt.datetime.combine(counts_until + dt.timedelta(days=1), dt.time(12), local_tz())
        rows = rows.filter(taken_at__lte=end)
    return rows.order_by("-taken_at").first()


def raw_points(snap: PostSnapshot | None, platform: str, conf: SocialSettings) -> Decimal:
    if snap is None:
        return Decimal(0)
    views = Decimal(snap.views)
    comments = Decimal(snap.good_comments if platform == Platform.INSTAGRAM else snap.comments)
    shares = Decimal(snap.shares)
    comments = min(comments, (views * RATIO_CAP).to_integral_value(rounding="ROUND_FLOOR"))
    shares = min(shares, (views * RATIO_CAP).to_integral_value(rounding="ROUND_FLOOR"))
    return (
        views * conf.view_points
        + Decimal(snap.likes) * conf.like_points
        + comments * conf.comment_points
        + shares * conf.share_points
    )


def normal(post: SocialPost, conf: SocialSettings) -> Decimal | None:
    """The median points of the account's last 10 posts before this one (3 needed)."""
    earlier = (
        SocialPost.objects.filter(handle=post.handle, status=SocialPost.Status.APPROVED)
        .exclude(pk=post.pk)
        .exclude(flag=F.FAKE)
        .filter(created_at__lt=post.created_at)
        .order_by("-created_at")[:10]
    )
    values = [raw_points(counted_snapshot(p), p.platform, conf) for p in earlier]
    values = [v for v in values if v > 0]
    return Decimal(statistics.median(values)) if len(values) >= 3 else None


def post_points(
    post: SocialPost, conf: SocialSettings | None = None, counts_until: dt.date | None = None
) -> Decimal:
    """What a post adds to its platform's pot, after the per-post cap and flags."""
    conf = conf or SocialSettings.get()
    if post.status != SocialPost.Status.APPROVED or post.flag == F.FAKE:
        return Decimal(0)
    pts = raw_points(counted_snapshot(post, counts_until), post.platform, conf)
    usual = normal(post, conf)
    if post.flag == F.FLAGGED:
        return min(pts, usual) if usual is not None else Decimal(0)
    if post.flag != F.CLEARED and usual is not None:
        pts = min(pts, usual * POST_CAP_TIMES)
    return pts


# -- flags ---------------------------------------------------------------------------------------


def check(post: SocialPost, conf: SocialSettings | None = None) -> str:
    """Flag a post whose numbers look bought. Returns the reason ("" if it looks fine)."""
    if post.flag:  # already flagged, cleared or confirmed
        return ""
    conf = conf or SocialSettings.get()
    snaps = list(post.snapshots.order_by("taken_at"))
    if not snaps:
        return ""
    s = snaps[-1]
    reasons = []
    if s.views >= 1000 and (s.likes + s.comments) / s.views < 0.005:
        reasons.append("lots of views with almost no likes or comments")
    if s.views >= 200 and s.likes / s.views > 0.30:
        reasons.append("likes above 30% of views")
    if len(snaps) >= 2 and post.posted_at:
        a, b = snaps[-2], snaps[-1]
        gain = b.views - a.views
        late = b.taken_at - post.posted_at > dt.timedelta(days=2)
        if late and gain > 5000 and gain > 10 * max(a.views, 1):
            reasons.append("a big one-day jump in views well after it was posted")
    if post.platform == Platform.INSTAGRAM:
        if burst(s.comment_times):
            reasons.append("most comments came within a few minutes")
        if s.comments >= 20 and s.good_comments / s.comments < 0.3:
            reasons.append("most comments are emoji, copies or one or two words")
    usual = normal(post, conf)
    if usual and raw_points(s, post.platform, conf) > usual * POST_CAP_TIMES:
        reasons.append("far above this account's normal (could be a real viral post)")
    if reasons:
        flag(post, "; ".join(reasons).capitalize() + ".")
    return "; ".join(reasons)


def flag(post: SocialPost, reason: str) -> None:
    post.flag, post.flag_reason, post.flagged_at = F.FLAGGED, reason[:300], timezone.now()
    post.save(update_fields=["flag", "flag_reason", "flagged_at", "updated_at"])


def decide(post: SocialPost, fake: bool, actor=None) -> SocialPost:
    """Staff: Clear (counts in full, within the account and team caps) or Confirm fake."""
    post.flag = F.FAKE if fake else F.CLEARED
    post.reviewed_by, post.reviewed_at = actor, timezone.now()
    post.save(update_fields=["flag", "reviewed_by", "reviewed_at", "updated_at"])
    return post


def report(post: SocialPost, user, reason: str = "") -> bool:
    """Anyone signed in can report a post's numbers; staff decide. True if newly reported."""
    from .models import PostReport

    _, made = PostReport.objects.get_or_create(
        post=post, user=user, defaults={"reason": reason[:200]}
    )
    if made and not post.flag:
        flag(post, f"Reported: {reason}".strip()[:300] if reason else "Reported by a fan.")
    return made


# -- pots ----------------------------------------------------------------------------------------


def _team_id(h: SocialHandle) -> int | None:
    if h.team_id:
        return h.team_id
    return h.player.current_team_id if h.player_id else None


def fake_handles(weeks: list[dt.date]) -> set[int]:
    """Handles with a confirmed fake post in these weeks: their reach counts 0 for them."""
    return set(
        SocialPost.objects.filter(week__in=weeks, flag=F.FAKE).values_list("handle_id", flat=True)
    )


def strikes_by_team(weeks: list[dt.date]) -> dict[int, int]:
    """Confirmed fake posts per team (team account + its players) in these weeks."""
    out: dict[int, int] = defaultdict(int)
    for post in SocialPost.objects.filter(week__in=weeks, flag=F.FAKE).select_related(
        "handle__player"
    ):
        tid = _team_id(post.handle)
        if tid:
            out[tid] += 1
    return out


def pot(
    platform: str, weeks: list[dt.date], conf: SocialSettings | None = None,
    cap: int | None = None,
    window: dict | None = None,
) -> dict:  # fmt: skip
    """One platform's pot for a Road: points after the caps, the naira and the top posts."""
    conf = conf or SocialSettings.get()
    cap = conf.pot_cap if cap is None else cap
    from .services import in_window

    posts = list(
        SocialPost.objects.filter(
            platform=platform, week__in=weeks, status=SocialPost.Status.APPROVED
        ).select_related("handle__player", "handle__team", "handle__connection")
    )
    posts = [p for p in posts if in_window(p, window)]
    connected = [p for p in posts if hasattr(p.handle, "connection")]
    until = window["counts_until"] if window else None
    per_naira = (
        conf.ig_points_per_naira if platform == Platform.INSTAGRAM else conf.tt_points_per_naira
    )
    if not SocialHandle.objects.filter(platform=platform, connection__isnull=False).exists():
        naira = min(len(posts) * conf.fallback_naira_per_post, cap)
        return {
            "platform": platform, "mode": "posts", "posts": len(posts), "points": 0,
            "naira": naira // 10_000 * 10_000, "cap": cap, "top": [],
        }  # fmt: skip
    banned = fake_handles(weeks)
    by_post = {p.pk: post_points(p, conf, until) for p in connected if p.handle_id not in banned}
    total = sum(by_post.values(), Decimal(0))
    # The caps: one account at most 5% of the platform's points, one team at most 15%.
    account: dict[int, Decimal] = defaultdict(Decimal)
    team: dict[int, Decimal] = defaultdict(Decimal)
    for p in connected:
        if p.pk in by_post:
            account[p.handle_id] += by_post[p.pk]
    capped_accounts = {h: min(v, total * ACCOUNT_SHARE) for h, v in account.items()}
    handles = {p.handle_id: p.handle for p in connected}
    for h, v in capped_accounts.items():
        tid = _team_id(handles[h])
        team[tid or -h] += v
    points = sum((min(v, total * TEAM_SHARE) for v in team.values()), Decimal(0))
    naira = int(points / per_naira) if per_naira else 0
    naira = min(naira, cap) // 10_000 * 10_000
    top = sorted(((by_post[p.pk], p) for p in connected if p.pk in by_post), key=lambda x: -x[0])[
        :5
    ]
    return {
        "platform": platform, "mode": "reach", "posts": len(connected),
        "points": int(points), "naira": naira, "cap": cap,
        "top": [{"id": p.pk, "url": p.url, "owner": p.handle.owner_name,
                 "points": int(v), "flag": p.flag} for v, p in top],
    }  # fmt: skip


def pool(weeks: list[dt.date], cap: int | None = None, window: dict | None = None) -> dict:
    """Both pots. ``cap`` is a total for the month, split evenly between the platforms."""
    conf = SocialSettings.get()
    each = None if cap is None else cap // 2
    ig = pot(Platform.INSTAGRAM, weeks, conf, each, window)
    tt = pot(Platform.TIKTOK, weeks, conf, each, window)
    return {"instagram": ig, "tiktok": tt, "total": ig["naira"] + tt["naira"]}
