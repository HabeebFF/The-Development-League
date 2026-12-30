"""The daily pull from connected accounts (06:00 Lagos).

For each connected Instagram or TikTok account: keep its token alive, read its posts from the
last 5 weeks, add any post that tags TDL (no link pasting needed once connected; Instagram
posts are checked from the caption, so staff don't have to), take a snapshot of each post's
numbers, and flag the ones that look bought.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections import Counter

from django.db import IntegrityError, transaction
from django.utils import timezone

from . import platforms, reach, services
from .models import (
    Platform,
    PostSnapshot,
    SocialConnection,
    SocialHandle,
    SocialPost,
    SocialSettings,
)
from .services import has_hashtag, has_mention, week_of

log = logging.getLogger(__name__)
ST = SocialPost.Status
LOOK_BACK = dt.timedelta(weeks=5)


def tags_tdl(caption: str, platform: str, conf: SocialSettings) -> bool:
    return has_hashtag(caption, conf.hashtag) or has_mention(caption, conf.tdl_handle(platform))


def _match(
    conn: SocialConnection,
    m: platforms.Media,
    conf: SocialSettings,
    win: dict | None = None,
    now=None,
) -> SocialPost | None:
    """The post on the site for this media, made or approved here when the caption tags TDL."""
    handle = conn.handle
    post = SocialPost.objects.filter(platform=handle.platform, post_id=m.post_id).first()
    if post is not None and post.handle_id != handle.pk:
        return None  # someone else claimed it; staff sort it out
    ok = tags_tdl(m.caption, handle.platform, conf)
    if post is None:
        if not ok or not m.posted_at:
            return None
        if services.window_error(m.posted_at, win, now):
            return None  # posted before (or after) this month's posting window
        post = SocialPost(
            handle=handle,
            platform=handle.platform,
            post_id=m.post_id,
            url=m.url[:300],
            week=week_of(m.posted_at),
            posted_at=m.posted_at,
            caption=m.caption[:2000],
            status=ST.APPROVED,
            checked_by=SocialPost.CheckedBy.SITE,
            external_id=m.external_id,
        )
        try:
            with transaction.atomic():
                post.save()
        except IntegrityError:
            return None
        return post
    changed = ["external_id", "caption", "updated_at"]
    post.external_id, post.caption = m.external_id, m.caption[:2000]
    if m.posted_at and not post.posted_at:
        post.posted_at = m.posted_at
        changed.append("posted_at")
    if post.status == ST.PENDING:
        post.checked_by = SocialPost.CheckedBy.SITE
        if ok:
            post.status, post.reason = ST.APPROVED, ""
        else:
            post.status = ST.REJECTED
            post.reason = f"Not counted: the caption has no #{conf.hashtag} or TDL tag."
        changed += ["status", "reason", "checked_by"]
    post.save(update_fields=changed)
    return post


def sync_connection(
    conn: SocialConnection,
    *,
    call=platforms.http,
    now=None,
    conf: SocialSettings | None = None,
    copies: set[str] | None = None,
) -> int:
    """Pull one account. Returns how many posts got a new snapshot."""
    now = now or timezone.now()
    conf = conf or SocialSettings.get()
    win = services.post_window(now)
    ig = conn.handle.platform == Platform.INSTAGRAM
    margin = dt.timedelta(days=7) if ig else dt.timedelta(hours=2)
    if conn.expires_at and conn.expires_at - now < margin:
        platforms.refresh(conn, call=call)
    media = platforms.recent_media(conn, now - LOOK_BACK, call=call)
    tdl = set(
        SocialHandle.objects.filter(platform=conn.handle.platform).values_list("handle", flat=True)
    ) | {conf.tdl_handle(conn.handle.platform)}
    done = 0
    for m in media:
        post = _match(conn, m, conf, win, now)
        if post is None or post.status != ST.APPROVED:
            continue
        snap = PostSnapshot(
            post=post,
            taken_at=now,
            views=m.views,
            likes=m.likes,
            comments=m.comments,
            shares=m.shares,
        )
        young = not m.posted_at or now - m.posted_at <= dt.timedelta(days=reach.COUNT_DAYS + 1)
        if conn.handle.platform == Platform.INSTAGRAM and young and m.comments:
            try:
                comments = platforms.ig_comments(conn, m, call=call)
            except platforms.PlatformError:
                comments = []
            snap.good_comments = reach.good_comments(
                comments, conn.handle.handle, tdl - {conn.handle.handle}, copies or set()
            )
            snap.comment_times = [c["at"] for c in comments if c.get("at")][:500]
        elif conn.handle.platform == Platform.INSTAGRAM:
            last = post.snapshots.order_by("-taken_at").first()
            snap.good_comments = last.good_comments if last else 0
        snap.save()
        reach.check(post, conf)
        done += 1
    conn.last_sync_at, conn.last_error = now, ""
    conn.save(update_fields=["last_sync_at", "last_error", "updated_at"])
    return done


def copied_comments(call=platforms.http) -> set[str]:
    """Comment texts (5+ words) seen on 3+ different TDL posts: copy-paste comment farms."""
    seen: Counter[str] = Counter()
    for conn in SocialConnection.objects.filter(handle__platform=Platform.INSTAGRAM):
        try:
            for m in platforms.recent_media(conn, timezone.now() - dt.timedelta(days=8), call=call):
                texts = {reach._norm(c["text"]) for c in platforms.ig_comments(conn, m, call=call)}
                seen.update(t for t in texts if len(t.split()) >= 5)
        except platforms.PlatformError:
            continue
    return {t for t, n in seen.items() if n >= 3}


def sync_all(call=platforms.http) -> dict:
    conf = SocialSettings.get()
    copies = (
        copied_comments(call=call)
        if SocialConnection.objects.filter(handle__platform=Platform.INSTAGRAM).exists()
        else set()
    )
    out = {"accounts": 0, "posts": 0, "errors": 0}
    for conn in SocialConnection.objects.select_related("handle"):
        try:
            out["posts"] += sync_connection(conn, call=call, conf=conf, copies=copies)
            out["accounts"] += 1
        except platforms.PlatformError as exc:
            log.warning("socials sync failed for %s: %s", conn, exc)
            conn.last_error = str(exc)[:300]
            conn.save(update_fields=["last_error", "updated_at"])
            out["errors"] += 1
    return out
