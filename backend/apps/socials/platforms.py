"""Instagram (Instagram API with Instagram Login) and TikTok (Login Kit + Display API).

Only what the monthly tournament needs: sign in, who the account is, its recent posts with
their numbers, and (Instagram) the comments on a post. Every call goes through ``http`` so the
tests can stand in for the platforms.

Instagram needs a Business or Creator account and the scopes instagram_business_basic,
instagram_business_manage_insights and instagram_business_manage_comments. TikTok needs
user.info.basic, user.info.profile and video.list. Both apps need the platform's review
before anyone but the app's own testers can connect.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from django.conf import settings

from .models import Platform

IG_AUTH = "https://www.instagram.com/oauth/authorize"
IG_TOKEN = "https://api.instagram.com/oauth/access_token"
IG_GRAPH = "https://graph.instagram.com"
IG_VERSION = "v26.0"
IG_SCOPES = (
    "instagram_business_basic,instagram_business_manage_insights,instagram_business_manage_comments"
)
TT_AUTH = "https://www.tiktok.com/v2/auth/authorize/"
TT_API = "https://open.tiktokapis.com/v2"
TT_SCOPES = "user.info.basic,user.info.profile,video.list"


class PlatformError(Exception):
    pass


def http(
    method: str,
    url: str,
    *,
    params: dict | None = None,
    data: dict | None = None,
    json_body: dict | None = None,
    headers: dict | None = None,
) -> dict:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    body = None
    hdrs = {"User-Agent": "TDL/1.0", **(headers or {})}
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    elif json_body is not None:
        body = json.dumps(json_body).encode()
        hdrs["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310 (fixed hosts)
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8"))
        except ValueError:
            detail = {}
        raise PlatformError(f"{exc.code}: {detail or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise PlatformError(str(exc)) from exc


def configured(platform: str) -> bool:
    if platform == Platform.INSTAGRAM:
        return bool(settings.INSTAGRAM_APP_ID and settings.INSTAGRAM_APP_SECRET)
    return bool(settings.TIKTOK_CLIENT_KEY and settings.TIKTOK_CLIENT_SECRET)


def redirect_uri(platform: str) -> str:
    return f"{settings.FRONTEND_URL}/api/v1/socials/connect/{platform.lower()}/callback"


def authorize_url(platform: str, state: str) -> str:
    if platform == Platform.INSTAGRAM:
        q = {
            "client_id": settings.INSTAGRAM_APP_ID,
            "redirect_uri": redirect_uri(platform),
            "response_type": "code",
            "scope": IG_SCOPES,
            "state": state,
        }
        return f"{IG_AUTH}?{urllib.parse.urlencode(q)}"
    q = {
        "client_key": settings.TIKTOK_CLIENT_KEY,
        "redirect_uri": redirect_uri(platform),
        "response_type": "code",
        "scope": TT_SCOPES,
        "state": state,
    }
    return f"{TT_AUTH}?{urllib.parse.urlencode(q)}"


@dataclass
class Tokens:
    external_id: str
    username: str
    access_token: str
    refresh_token: str = ""
    expires_at: dt.datetime | None = None
    refresh_expires_at: dt.datetime | None = None


def _in(seconds) -> dt.datetime | None:
    if not seconds:
        return None
    return dt.datetime.now(dt.UTC) + dt.timedelta(seconds=int(seconds))


def exchange(platform: str, code: str, call=http) -> Tokens:
    """Code from the sign-in page -> long-lived tokens and the account's username."""
    if platform == Platform.INSTAGRAM:
        short = call(
            "POST",
            IG_TOKEN,
            data={
                "client_id": settings.INSTAGRAM_APP_ID,
                "client_secret": settings.INSTAGRAM_APP_SECRET,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri(platform),
                "code": code,
            },
        )
        long = call(
            "GET",
            f"{IG_GRAPH}/access_token",
            params={
                "grant_type": "ig_exchange_token",
                "client_secret": settings.INSTAGRAM_APP_SECRET,
                "access_token": short["access_token"],
            },
        )
        me = call(
            "GET",
            f"{IG_GRAPH}/{IG_VERSION}/me",
            params={"fields": "user_id,username", "access_token": long["access_token"]},
        )
        return Tokens(
            external_id=str(me.get("user_id") or short.get("user_id")),
            username=(me.get("username") or "").lower(),
            access_token=long["access_token"],
            expires_at=_in(long.get("expires_in")),
        )
    tok = call(
        "POST",
        f"{TT_API}/oauth/token/",
        data={
            "client_key": settings.TIKTOK_CLIENT_KEY,
            "client_secret": settings.TIKTOK_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri(platform),
        },
    )
    if "access_token" not in tok:
        raise PlatformError(tok.get("error_description") or "TikTok didn't sign you in.")
    me = call(
        "GET",
        f"{TT_API}/user/info/",
        params={"fields": "open_id,username"},
        headers={"Authorization": f"Bearer {tok['access_token']}"},
    )
    user = (me.get("data") or {}).get("user") or {}
    return Tokens(
        external_id=tok.get("open_id") or user.get("open_id", ""),
        username=(user.get("username") or "").lower(),
        access_token=tok["access_token"],
        refresh_token=tok.get("refresh_token", ""),
        expires_at=_in(tok.get("expires_in")),
        refresh_expires_at=_in(tok.get("refresh_expires_in")),
    )


def refresh(conn, call=http) -> None:
    """Keep a connection's token alive (Instagram: 60 days; TikTok: a day, refresh a year)."""
    platform = conn.handle.platform
    if platform == Platform.INSTAGRAM:
        out = call(
            "GET",
            f"{IG_GRAPH}/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": conn.access_token},
        )
        conn.access_token = out["access_token"]
        conn.expires_at = _in(out.get("expires_in"))
    else:
        out = call(
            "POST",
            f"{TT_API}/oauth/token/",
            data={
                "client_key": settings.TIKTOK_CLIENT_KEY,
                "client_secret": settings.TIKTOK_CLIENT_SECRET,
                "grant_type": "refresh_token",
                "refresh_token": conn.refresh_token,
            },
        )
        if "access_token" not in out:
            raise PlatformError(out.get("error_description") or "TikTok refused the refresh.")
        conn.access_token = out["access_token"]
        conn.refresh_token = out.get("refresh_token", conn.refresh_token)
        conn.expires_at = _in(out.get("expires_in"))
        conn.refresh_expires_at = _in(out.get("refresh_expires_in"))
    conn.save(
        update_fields=[
            "access_token",
            "refresh_token",
            "expires_at",
            "refresh_expires_at",
            "updated_at",
        ]
    )


@dataclass
class Media:
    external_id: str
    post_id: str  # Instagram shortcode / TikTok video id (matches SocialPost.post_id)
    url: str
    caption: str
    posted_at: dt.datetime | None
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0  # shares + saves
    comment_list: list[dict] = field(default_factory=list)  # Instagram: text, username, time


def _ts(value) -> dt.datetime | None:
    if not value:
        return None
    if isinstance(value, int | float):
        return dt.datetime.fromtimestamp(value, tz=dt.UTC)
    return dt.datetime.fromisoformat(str(value).replace("+0000", "+00:00"))


def recent_media(conn, since: dt.datetime, call=http) -> list[Media]:
    """The account's posts since ``since``, newest first, with their numbers."""
    if conn.handle.platform == Platform.INSTAGRAM:
        return _ig_media(conn, since, call)
    return _tt_media(conn, since, call)


def _ig_media(conn, since, call) -> list[Media]:
    out: list[Media] = []
    page = call(
        "GET",
        f"{IG_GRAPH}/{IG_VERSION}/me/media",
        params={
            "fields": "id,caption,permalink,shortcode,timestamp,like_count,comments_count",
            "limit": 50,
            "access_token": conn.access_token,
        },
    )
    for item in page.get("data", []):
        posted = _ts(item.get("timestamp"))
        if posted and posted < since:
            break
        m = Media(
            external_id=str(item["id"]),
            post_id=item.get("shortcode") or "",
            url=item.get("permalink") or "",
            caption=item.get("caption") or "",
            posted_at=posted,
            likes=int(item.get("like_count") or 0),
            comments=int(item.get("comments_count") or 0),
        )
        try:
            ins = call(
                "GET",
                f"{IG_GRAPH}/{IG_VERSION}/{m.external_id}/insights",
                params={"metric": "views,shares,saved", "access_token": conn.access_token},
            )
            values = {
                row["name"]: (row.get("values") or [{}])[0].get("value", 0)
                for row in ins.get("data", [])
            }
            m.views = int(values.get("views") or 0)
            m.shares = int(values.get("shares") or 0) + int(values.get("saved") or 0)
        except PlatformError:
            pass  # a post type without insights: counts its likes and comments only
        out.append(m)
    return out


def ig_comments(conn, media: Media, call=http) -> list[dict]:
    page = call(
        "GET",
        f"{IG_GRAPH}/{IG_VERSION}/{media.external_id}/comments",
        params={
            "fields": "id,text,username,timestamp",
            "limit": 100,
            "access_token": conn.access_token,
        },
    )
    return [
        {
            "text": c.get("text") or "",
            "username": (c.get("username") or "").lower(),
            "at": c.get("timestamp"),
        }
        for c in page.get("data", [])
    ]


def _tt_media(conn, since, call) -> list[Media]:
    out: list[Media] = []
    fields = (
        "id,create_time,title,video_description,share_url,"
        "view_count,like_count,comment_count,share_count"
    )
    body: dict = {"max_count": 20}
    for _ in range(5):  # at most 100 videos
        page = call(
            "POST",
            f"{TT_API}/video/list/",
            params={"fields": fields},
            json_body=body,
            headers={"Authorization": f"Bearer {conn.access_token}"},
        )
        data = page.get("data") or {}
        done = False
        for v in data.get("videos", []):
            posted = _ts(v.get("create_time"))
            if posted and posted < since:
                done = True
                break
            out.append(
                Media(
                    external_id=str(v["id"]),
                    post_id=str(v["id"]),
                    url=v.get("share_url")
                    or f"https://www.tiktok.com/@{conn.handle.handle}/video/{v['id']}",
                    caption=v.get("video_description") or v.get("title") or "",
                    posted_at=posted,
                    views=int(v.get("view_count") or 0),
                    likes=int(v.get("like_count") or 0),
                    comments=int(v.get("comment_count") or 0),
                    shares=int(v.get("share_count") or 0),
                )
            )
        if done or not data.get("has_more"):
            break
        body["cursor"] = data.get("cursor")
    return out
