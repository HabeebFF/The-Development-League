"""Handles, post links and their checks, and each week's post count.

A week runs Monday 00:00 to Sunday 23:59 Lagos time. A team account is asked for
``team_posts_per_week`` posts a week and a player for ``player_posts_per_week``; a post is one
piece of content on both Instagram and TikTok, so each platform's approved posts (up to the
weekly number) count half: 3 on both = 3, 3 on TikTok only = 1.5.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.league.models import Player, Team
from apps.scrims.services import local_tz

from .models import Platform, SocialHandle, SocialPost, SocialSettings

ST = SocialPost.Status
TIKTOK_OEMBED = "https://www.tiktok.com/oembed"
HANDLE_RE = re.compile(r"^[a-z0-9._]{1,30}$")


class SocialError(Exception):
    """A rule stopped the change; the message is shown to the person as it is."""


# -- weeks ---------------------------------------------------------------------------------------


def monday(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())


def week_of(moment: dt.datetime) -> dt.date:
    return monday(timezone.localtime(moment, local_tz()).date())


def this_week(now: dt.datetime | None = None) -> dt.date:
    return week_of(now or timezone.now())


def open_weeks(now: dt.datetime | None = None) -> list[dt.date]:
    """Weeks a post can still be added to: this week, and last week until Monday ends."""
    now = now or timezone.now()
    week = this_week(now)
    if timezone.localtime(now, local_tz()).weekday() == 0:
        return [week, week - dt.timedelta(days=7)]
    return [week]


def lagos_day(moment: dt.datetime) -> dt.date:
    return timezone.localtime(moment, local_tz()).date()


def post_window(now: dt.datetime | None = None) -> dict | None:
    """This month's posting window from the monthly Road: {"from", "until", "counts_until"}
    (Lagos dates). None when no Road is set up (then no date limits apply)."""
    from apps.monthly import services as monthly

    road = monthly.current(lagos_day(now or timezone.now()))
    return monthly.window(road) if road else None


def fmt_day(day: dt.date) -> str:
    return f"{day:%a} {day.day} {day:%b}"


def window_error(posted_at: dt.datetime | None, win: dict | None, now=None) -> str:
    """Why a post can't count under the window ("" if it can)."""
    if win is None:
        return ""
    today = lagos_day(now or timezone.now())
    if today < win["from"]:
        return f"Posting opens on {fmt_day(win['from'])}."
    if posted_at is None:
        return "" if today <= win["until"] else f"Posting closed on {fmt_day(win['until'])}."
    day = lagos_day(posted_at)
    if day < win["from"]:
        return (
            f"That post is from {fmt_day(day)}. Only posts made from {fmt_day(win['from'])} "
            f"to {fmt_day(win['until'])} count."
        )
    if day > win["until"]:
        return f"Posting closed on {fmt_day(win['until'])}."
    return ""


def in_window(post: SocialPost, win: dict | None) -> bool:
    """A post published inside the window (a post with no known date: by its week)."""
    if win is None:
        return True
    if post.posted_at is not None:
        return win["from"] <= lagos_day(post.posted_at) <= win["until"]
    return monday(win["from"]) <= post.week <= win["until"]


# -- handles -------------------------------------------------------------------------------------


def clean_handle(raw: str) -> str:
    """'@Slf.Zaza', 'instagram.com/slf.zaza/' or 'tiktok.com/@slf.zaza' -> 'slf.zaza'."""
    text = (raw or "").strip()
    if "/" in text:
        path = urllib.parse.urlparse(text if "//" in text else f"https://{text}").path
        parts = [p for p in path.split("/") if p]
        text = parts[0] if parts else ""
    text = text.lstrip("@").lower()
    if not HANDLE_RE.match(text):
        raise SocialError("That doesn't look like a handle: letters, numbers, dots and _ only.")
    return text


def handles_of(*, team: Team | None = None, player: Player | None = None) -> dict:
    rows = (
        SocialHandle.objects.filter(team=team)
        if team
        else SocialHandle.objects.filter(player=player)
    )
    return {h.platform: h for h in rows}


def set_handle(
    platform: str, raw: str, *, team: Team | None = None, player: Player | None = None,
    staff: bool = False,
) -> SocialHandle | None:  # fmt: skip
    """Add, change or (with an empty handle) remove one account. Locked handles need staff."""
    if platform not in Platform.values:
        raise SocialError("Pick Instagram or TikTok.")
    current = handles_of(team=team, player=player).get(platform)
    if current and current.locked and not staff:
        raise SocialError(
            f"Your {current.get_platform_display()} handle is locked for this month. "
            "Ask staff to change it."
        )
    if not (raw or "").strip():
        if current:
            if current.posts.exists():
                raise SocialError("This handle has posts; ask staff to change it.")
            current.delete()
        return None
    handle = clean_handle(raw)
    taken = SocialHandle.objects.filter(platform=platform, handle=handle)
    if current:
        taken = taken.exclude(pk=current.pk)
    if taken.exists():
        raise SocialError(f"@{handle} is already registered by someone else.")
    if current:
        current.handle = handle
        current.save(update_fields=["handle", "updated_at"])
        return current
    return SocialHandle.objects.create(platform=platform, handle=handle, team=team, player=player)


def can_post_for_team(user, team: Team) -> bool:
    """The team's managers, its linked players, and staff."""
    from apps.scrims.services import can_register

    return can_register(user, team)


def can_edit_team_handles(user, team: Team) -> bool:
    return bool(user and user.is_authenticated and (user.is_league_staff or user.manages(team)))


def player_of(user) -> Player | None:
    if not user or not user.is_authenticated:
        return None
    return Player.objects.filter(user=user).select_related("current_team").first()


# -- links ---------------------------------------------------------------------------------------


@dataclass
class Link:
    platform: str
    post_id: str
    url: str
    author: str = ""


def _resolve(url: str) -> str:
    """Follow a short link (vm.tiktok.com/...) to the full one."""
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 (tiktok only)
            return response.geturl()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise SocialError(
            "Couldn't open that short link. Open the video and copy its full link."
        ) from exc


def parse_link(raw: str, *, resolve=_resolve) -> Link:
    text = (raw or "").strip()
    if not text:
        raise SocialError("Paste the post's link.")
    if "//" not in text:
        text = f"https://{text}"
    parsed = urllib.parse.urlparse(text)
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    parts = [p for p in parsed.path.split("/") if p]
    if host in ("vm.tiktok.com", "vt.tiktok.com") or (host == "tiktok.com" and parts[:1] == ["t"]):
        return parse_link(resolve(text), resolve=resolve)
    if host == "tiktok.com":
        if len(parts) >= 3 and parts[0].startswith("@") and parts[1] in ("video", "photo"):
            post_id = parts[2]
            if post_id.isdigit():
                author = parts[0][1:].lower()
                return Link(
                    Platform.TIKTOK, post_id, f"https://www.tiktok.com/@{author}/video/{post_id}",
                    author,
                )  # fmt: skip
        raise SocialError("That isn't a TikTok video link. Open the video and copy its link.")
    if host in ("instagram.com", "instagr.am"):
        for i, part in enumerate(parts[:-1]):
            if part in ("p", "reel", "reels", "tv"):
                code = parts[i + 1]
                if re.fullmatch(r"[A-Za-z0-9_-]{5,40}", code):
                    kind = "reel" if part in ("reel", "reels") else "p"
                    return Link(
                        Platform.INSTAGRAM, code, f"https://www.instagram.com/{kind}/{code}/"
                    )
        if parts[:1] == ["stories"]:
            raise SocialError("Stories don't count: they disappear after a day.")
        raise SocialError("That isn't an Instagram post or Reel link.")
    raise SocialError("Paste an Instagram or TikTok post link.")


def tiktok_time(video_id: str) -> dt.datetime | None:
    """A TikTok video ID's first 32 bits are its upload time (Unix seconds)."""
    try:
        seconds = int(video_id) >> 32
    except ValueError:
        return None
    if seconds < 1_400_000_000:  # before 2014: not a real upload time
        return None
    return dt.datetime.fromtimestamp(seconds, tz=dt.UTC)


def fetch_tiktok(url: str) -> dict | None:
    """TikTok's public embed lookup: caption ("title") and author. None if it can't be reached;
    {"missing": True} if TikTok says the video doesn't exist (deleted or private)."""
    query = urllib.parse.urlencode({"url": url})
    request = urllib.request.Request(f"{TIKTOK_OEMBED}?{query}", headers={"User-Agent": "TDL/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 (fixed host)
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 404):
            return {"missing": True}
        return None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def has_hashtag(text: str, tag: str) -> bool:
    return bool(re.search(rf"#{re.escape(tag)}(?![\w])", text or "", re.IGNORECASE))


def has_mention(text: str, handle: str) -> bool:
    return bool(handle) and bool(
        re.search(rf"@{re.escape(handle)}(?![\w.])", text or "", re.IGNORECASE)
    )


# -- adding a post -------------------------------------------------------------------------------


def _check_tiktok(post: SocialPost, conf: SocialSettings, fetch=fetch_tiktok) -> None:
    """Approve, reject or leave for staff, from what TikTok says about the video."""
    data = fetch(post.url)
    if data is None:
        post.reason = "TikTok couldn't be reached; staff will check it."
        return
    if data.get("missing"):
        post.status, post.checked_by = ST.REJECTED, SocialPost.CheckedBy.SITE
        post.reason = "TikTok says this video doesn't exist or is private."
        return
    caption = data.get("title") or ""
    author = (data.get("author_unique_id") or "").lower()
    post.caption = caption[:2000]
    problems = []
    if author and author != post.handle.handle:
        problems.append(f"it was posted by @{author}, not @{post.handle.handle}")
    if not has_hashtag(caption, conf.hashtag):
        problems.append(f"the caption has no #{conf.hashtag}")
    if conf.tiktok_handle and not has_mention(caption, conf.tiktok_handle):
        problems.append(f"the caption doesn't tag @{conf.tiktok_handle}")
    if post.posted_at and week_of(post.posted_at) != post.week:
        problems.append("it wasn't posted that week")
    if problems:
        post.status, post.checked_by = ST.REJECTED, SocialPost.CheckedBy.SITE
        post.reason = ("Not counted: " + "; ".join(problems) + ".")[:200]
    elif not author or not conf.tiktok_handle:
        post.reason = "Staff will check the tag."
    else:
        post.status, post.checked_by = ST.APPROVED, SocialPost.CheckedBy.SITE
        post.reason = ""


def add_post(
    user, raw_url: str, *, team: Team | None = None, week: dt.date | None = None,
    now: dt.datetime | None = None, fetch=fetch_tiktok, resolve=_resolve,
) -> SocialPost:  # fmt: skip
    """A player adds a post from their own account, or (with ``team``) from the team account."""
    if team is not None:
        if not can_post_for_team(user, team):
            raise SocialError("Only the team's manager and linked players can add team posts.")
        owner = {"team": team}
    else:
        player = player_of(user)
        if player is None:
            raise SocialError("Link your game UID on My account first.")
        if not player.current_team_id:
            raise SocialError("Only players on a team's roster can add posts.")
        owner = {"player": player}
    link = parse_link(raw_url, resolve=resolve)
    handle = handles_of(**owner).get(link.platform)
    if handle is None:
        name = Platform(link.platform).label
        raise SocialError(f"Add the {name} handle first, under Socials.")
    if link.author and link.author != handle.handle:
        raise SocialError(f"That video is from @{link.author}, not @{handle.handle}.")
    now = now or timezone.now()
    weeks = open_weeks(now)
    posted_at = tiktok_time(link.post_id) if link.platform == Platform.TIKTOK else None
    if problem := window_error(posted_at, post_window(now), now):
        raise SocialError(problem)
    if posted_at is not None:
        week = week_of(posted_at)
        if week not in weeks:
            raise SocialError("That video wasn't posted this week, so it can't be added now.")
    week = week or weeks[0]
    if week not in weeks:
        raise SocialError("Posts can only be added for this week (and last week on Mondays).")

    existing = SocialPost.objects.filter(platform=link.platform, post_id=link.post_id).first()
    if existing:
        if existing.status != ST.REJECTED or existing.handle_id != handle.pk:
            raise SocialError("That post has already been added.")
        existing.delete()  # trying again after fixing the caption
    post = SocialPost(
        handle=handle, platform=link.platform, post_id=link.post_id, url=link.url, week=week,
        posted_at=posted_at, submitted_by=user,
    )  # fmt: skip
    if link.platform == Platform.TIKTOK:
        _check_tiktok(post, SocialSettings.get(), fetch=fetch)
    try:
        with transaction.atomic():
            post.save()
    except IntegrityError as exc:
        raise SocialError("That post has already been added.") from exc
    if post.status == ST.APPROVED:
        _lock(handle)
    return post


def remove_post(user, post: SocialPost) -> None:
    """Take back a post that isn't approved yet."""
    if post.status == ST.APPROVED and not user.is_league_staff:
        raise SocialError("Approved posts can't be taken back.")
    if not (user.is_league_staff or post.submitted_by_id == user.pk or _owns(user, post.handle)):
        raise SocialError("That isn't your post.")
    post.delete()


def _owns(user, handle: SocialHandle) -> bool:
    if handle.team_id:
        return can_post_for_team(user, handle.team)
    return bool(handle.player.user_id and handle.player.user_id == user.pk)


def _lock(handle: SocialHandle) -> None:
    if not handle.locked:
        handle.locked = True
        handle.save(update_fields=["locked", "updated_at"])


# -- staff ---------------------------------------------------------------------------------------


def review(post: SocialPost, staff_user, approve: bool, reason: str = "") -> SocialPost:
    if not approve and not reason.strip():
        raise SocialError("Say why it's rejected, so they can fix it.")
    post.status = ST.APPROVED if approve else ST.REJECTED
    post.checked_by = SocialPost.CheckedBy.STAFF
    post.reason = "" if approve else reason.strip()[:200]
    post.reviewed_by, post.reviewed_at = staff_user, timezone.now()
    post.save(
        update_fields=["status", "checked_by", "reason", "reviewed_by", "reviewed_at", "updated_at"]
    )
    if approve:
        _lock(post.handle)
    return post


def recheck_tiktok(weeks: list[dt.date] | None = None, fetch=fetch_tiktok) -> int:
    """Mark approved TikTok posts that have since been deleted. Returns how many."""
    rows = SocialPost.objects.filter(platform=Platform.TIKTOK, status=ST.APPROVED)
    if weeks:
        rows = rows.filter(week__in=weeks)
    gone = 0
    for post in rows:
        data = fetch(post.url)
        if data and data.get("missing"):
            post.status, post.reason = ST.REMOVED, "Deleted from TikTok."
            post.save(update_fields=["status", "reason", "updated_at"])
            gone += 1
    return gone


# -- counting ------------------------------------------------------------------------------------


def per_week(kind: str) -> int:
    conf = SocialSettings.get()
    return conf.team_posts_per_week if kind == "team" else conf.player_posts_per_week


def week_counts(weeks: list[dt.date], *, teams=None, players=None, window=None) -> dict:
    """{("team"|"player", id): {week: {"IG": n, "TT": n}}} of approved posts (inside the
    posting window, when one is given)."""
    rows = SocialPost.objects.filter(status=ST.APPROVED, week__in=weeks)
    if window is not None:
        start = dt.datetime.combine(window["from"], dt.time(), local_tz())
        end = dt.datetime.combine(window["until"] + dt.timedelta(days=1), dt.time(), local_tz())
        from django.db.models import Q as _Q

        rows = rows.filter(_Q(posted_at__isnull=True) | _Q(posted_at__gte=start, posted_at__lt=end))
    if teams is not None or players is not None:
        from django.db.models import Q

        q = Q(pk__in=[])
        if teams is not None:
            q |= Q(handle__team__in=teams)
        if players is not None:
            q |= Q(handle__player__in=players)
        rows = rows.filter(q)
    out: dict = defaultdict(lambda: defaultdict(lambda: {"IG": 0, "TT": 0}))
    for team_id, player_id, week, platform in rows.values_list(
        "handle__team_id", "handle__player_id", "week", "platform"
    ):
        key = ("team", team_id) if team_id else ("player", player_id)
        out[key][week][platform] += 1
    return out


def week_posts(counts: dict, per: int) -> float:
    """One week's posts: each platform's count (up to ``per``) is worth half a post."""
    return (min(counts.get("IG", 0), per) + min(counts.get("TT", 0), per)) / 2


def progress(kind: str, owner_id: int, weeks: list[dt.date]) -> list[dict]:
    per = per_week(kind)
    key_kw = {"teams": [owner_id]} if kind == "team" else {"players": [owner_id]}
    counts = week_counts(weeks, **key_kw).get((kind, owner_id), {})
    out = []
    for w in weeks:
        c = counts.get(w, {"IG": 0, "TT": 0})
        posts = week_posts(c, per)
        out.append(
            {
                "week": w,
                "instagram": c.get("IG", 0),
                "tiktok": c.get("TT", 0),
                "posts": posts,
                "target": per,
                "met": posts >= per,
            }
        )
    return out
