"""Reach: points, the checks against bought numbers, the two pots, the daily pull, connecting."""

import datetime as dt
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import pytest
from django.core import signing
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Membership, StaffProfile, User
from apps.league.models import Player, Team
from apps.socials import platforms, reach, sync
from apps.socials.models import (
    PostReport,
    PostSnapshot,
    SocialConnection,
    SocialHandle,
    SocialPost,
    SocialSettings,
)

pytestmark = pytest.mark.django_db
ST, F = SocialPost.Status, SocialPost.Flag
WEEK = dt.date(2027, 1, 11)
POSTED = dt.datetime(2027, 1, 11, 18, 0, tzinfo=dt.UTC)
KEYS = {
    "INSTAGRAM_APP_ID": "app",
    "INSTAGRAM_APP_SECRET": "s",
    "TIKTOK_CLIENT_KEY": "k",
    "TIKTOK_CLIENT_SECRET": "s",
}


def user(email, staff=False) -> User:
    u = User.objects.create_user(email=email, password="a-Long-password-42", display_name=email[:6])
    if staff:
        StaffProfile.objects.create(user=u)
    return u


@pytest.fixture
def conf():
    c = SocialSettings.get()
    c.instagram_handle, c.tiktok_handle = "tdl.ig", "tdl.tt"
    c.save()
    return c


@pytest.fixture
def team():
    return Team.objects.create(name="SLF", slug="slf")


def handle(name, platform="TT", team=None, player=None, connect=True) -> SocialHandle:
    h = SocialHandle.objects.create(platform=platform, handle=name, team=team, player=player)
    if connect:
        SocialConnection.objects.create(handle=h, external_id=name, access_token="tok")
    return h


_n = iter(range(10_000))


def post(h, views=0, likes=0, comments=0, shares=0, good=0, week=WEEK, flag="", at=POSTED):
    p = SocialPost.objects.create(
        handle=h,
        platform=h.platform,
        post_id=f"p{next(_n)}",
        url="https://x.com/p",
        week=week,
        posted_at=at,
        status=ST.APPROVED,
        flag=flag,
    )
    PostSnapshot.objects.create(
        post=p,
        taken_at=at + dt.timedelta(days=1),
        views=views,
        likes=likes,
        comments=comments,
        shares=shares,
        good_comments=good,
    )
    return p


# -- points --------------------------------------------------------------------------------------


def test_points_use_the_weights_and_cap_comments_and_shares(conf, team):
    h = handle("slf.tt", team=team)
    # 1,000 views -> 500; 40 likes -> 200; comments and shares capped at 3% of views = 30 each.
    p = post(h, views=1000, likes=40, comments=100, shares=50)
    assert reach.post_points(p, conf) == Decimal(500 + 200 + 300 + 300)


def test_instagram_counts_only_good_comments(conf, team):
    h = handle("slf.ig", platform="IG", team=team)
    p = post(h, views=1000, comments=25, good=4)
    assert reach.post_points(p, conf) == Decimal(500 + 40)


def test_numbers_after_7_days_dont_count(conf, team):
    h = handle("slf.tt", team=team)
    p = post(h, views=100)
    PostSnapshot.objects.create(post=p, taken_at=POSTED + dt.timedelta(days=20), views=90_000)
    assert reach.post_points(p, conf) == Decimal(50)


def test_a_post_counts_at_most_5x_the_accounts_normal(conf, team):
    h = handle("slf.tt", team=team)
    for _ in range(3):
        post(h, views=200)  # 100 points each
    big = post(h, views=10_000)
    assert reach.post_points(big, conf) == Decimal(500)
    big.flag = F.CLEARED
    assert reach.post_points(big, conf) == Decimal(5000)
    big.flag = F.FLAGGED
    assert reach.post_points(big, conf) == Decimal(100)  # counts at the normal until checked
    big.flag = F.FAKE
    assert reach.post_points(big, conf) == 0


def test_good_comments_drop_bots_fillers_repeats_and_tdl():
    comments = [
        {"username": "fan1", "text": "That spray transfer was insane"},
        {"username": "fan1", "text": "Again a second comment from me"},
        {"username": "fan2", "text": "🔥🔥🔥"},
        {"username": "fan3", "text": "nice nice wow"},
        {"username": "slf.zaza", "text": "thanks for watching guys"},
        {"username": "cliq.ig", "text": "we will get you next time"},
        {"username": "bot9", "text": "Great content keep it up bro!"},
        {"username": "fan4", "text": "who is the IGL on this team"},
    ]
    n = reach.good_comments(comments, "slf.zaza", {"cliq.ig"}, {"great content keep it up bro"})
    assert n == 2


def test_burst_of_comments():
    base = dt.datetime(2027, 1, 11, 18, 0, tzinfo=dt.UTC)
    bunched = [(base + dt.timedelta(seconds=10 * i)).isoformat() for i in range(25)]
    spread = [(base + dt.timedelta(hours=i)).isoformat() for i in range(25)]
    assert reach.burst(bunched)
    assert not reach.burst(spread)


# -- flags ---------------------------------------------------------------------------------------


def test_views_with_no_likes_get_flagged(conf, team):
    h = handle("slf.tt", team=team)
    p = post(h, views=50_000, likes=10)
    assert reach.check(p, conf)
    p.refresh_from_db()
    assert p.flag == F.FLAGGED and "views" in p.flag_reason


def test_normal_post_is_not_flagged(conf, team):
    p = post(handle("slf.tt", team=team), views=5000, likes=400, comments=30)
    assert reach.check(p, conf) == ""
    p.refresh_from_db()
    assert p.flag == ""


def test_staff_decide_and_fans_report(conf, team):
    p = post(handle("slf.tt", team=team), views=5000, likes=400)
    fan, boss = user("fan@x.com"), user("staff@x.com", staff=True)
    api = APIClient()
    api.force_authenticate(fan)
    assert (
        api.post(f"/api/v1/socials/posts/{p.pk}/report", {"reason": "bot likes"}).status_code == 200
    )
    assert PostReport.objects.filter(post=p).count() == 1
    p.refresh_from_db()
    assert p.flag == F.FLAGGED
    assert api.post(f"/api/v1/admin/socials/posts/{p.pk}/flag", {"fake": True}).status_code == 403
    api.force_authenticate(boss)
    q = api.get("/api/v1/admin/socials/queue?status=FLAGGED").json()
    assert [r["id"] for r in q["results"]] == [p.pk] and q["counts"]["flagged"] == 1
    r = api.post(f"/api/v1/admin/socials/posts/{p.pk}/flag", {"fake": "true"})
    assert r.json()["flag"] == F.FAKE


# -- pots ----------------------------------------------------------------------------------------


def test_pot_falls_back_to_posts_when_nobody_is_connected(conf, team):
    h = handle("slf.tt", team=team, connect=False)
    for _ in range(12):
        post(h)
    pot = reach.pot("TT", [WEEK], conf)
    assert pot["mode"] == "posts" and pot["naira"] == 10_000  # 12 x ₦1,000, down to ₦10k


def test_pot_from_reach_with_account_and_team_caps(conf):
    weeks = [WEEK]
    teams = [Team.objects.create(name=f"T{i}", slug=f"t{i}") for i in range(30)]
    for t in teams:
        post(handle(f"{t.slug}.tt", team=t), views=6000)  # 3,000 points each
    star = Player.objects.create(
        game_uid=9, current_name_raw="W", display_name="W", search_name="w", current_team=teams[0]
    )
    whale = handle("whale.tt", player=star)
    post(whale, views=600_000)  # 300,000 points alone
    pot = reach.pot("TT", weeks, conf)
    # total 390,000; whale capped at 5% (19,500); team T0 then 22,500 (< 15% = 58,500).
    assert pot["mode"] == "reach"
    assert pot["points"] == 3000 * 29 + 22_500
    assert pot["naira"] == (3000 * 29 + 22_500) // 3 // 10_000 * 10_000
    assert pot["top"][0]["owner"] == "W"


def test_pot_is_capped_and_a_fake_zeroes_the_account(conf):
    teams = [Team.objects.create(name=f"T{i}", slug=f"t{i}") for i in range(30)]
    hs = [handle(f"{t.slug}.tt", team=t) for t in teams]
    for h in hs:
        post(h, views=600_000)
    assert reach.pot("TT", [WEEK], conf)["naira"] == 750_000
    post(hs[0], views=10, flag=F.FAKE)
    assert reach.strikes_by_team([WEEK]) == {teams[0].pk: 1}
    assert hs[0].pk in reach.fake_handles([WEEK])


# -- daily pull ----------------------------------------------------------------------------------


class FakeTikTok:
    def __init__(self, videos):
        self.videos = videos

    def __call__(self, method, url, **kw):
        if url.endswith("/video/list/"):
            return {"data": {"videos": self.videos, "has_more": False}}
        if url.endswith("/oauth/token/"):
            return {"access_token": "new", "refresh_token": "r2", "expires_in": 86400}
        raise AssertionError(url)


@override_settings(**KEYS)
def test_sync_adds_tagged_videos_and_snapshots_them(conf, team):
    h = handle("slf.tt", team=team)
    now = POSTED + dt.timedelta(days=1)
    ts = int(POSTED.timestamp())
    call = FakeTikTok(
        [
            {
                "id": "111",
                "create_time": ts,
                "video_description": "Booyah #TheDevelopmentLeague",
                "view_count": 2000,
                "like_count": 150,
                "comment_count": 12,
                "share_count": 5,
            },
            {
                "id": "222",
                "create_time": ts,
                "video_description": "cooking video",
                "view_count": 9000,
                "like_count": 1,
                "comment_count": 0,
                "share_count": 0,
            },
        ]
    )
    assert sync.sync_connection(h.connection, call=call, now=now) == 1
    p = SocialPost.objects.get(post_id="111")
    assert p.status == ST.APPROVED and p.week == WEEK and p.checked_by == "SITE"
    assert p.snapshots.get().views == 2000
    assert not SocialPost.objects.filter(post_id="222").exists()
    h.connection.refresh_from_db()
    assert h.connection.last_sync_at == now


@override_settings(**KEYS)
def test_sync_approves_a_pasted_instagram_post_from_its_caption(conf, team):
    h = handle("slf.ig", platform="IG", team=team)
    pending = SocialPost.objects.create(
        handle=h,
        platform="IG",
        post_id="C1a2B3c4D5e",
        url="https://instagram.com/p/C1a2B3c4D5e",
        week=WEEK,
        status=ST.PENDING,
    )

    def call(method, url, **kw):
        if url.endswith("/me/media"):
            return {
                "data": [
                    {
                        "id": "9",
                        "shortcode": "C1a2B3c4D5e",
                        "caption": "gg @tdl.ig",
                        "timestamp": "2027-01-11T18:00:00+0000",
                        "like_count": 30,
                        "comments_count": 2,
                        "permalink": "https://instagram.com/p/x",
                    }
                ]
            }
        if url.endswith("/insights"):
            return {
                "data": [
                    {"name": "views", "values": [{"value": 800}]},
                    {"name": "shares", "values": [{"value": 3}]},
                    {"name": "saved", "values": [{"value": 2}]},
                ]
            }
        if url.endswith("/comments"):
            return {
                "data": [
                    {"text": "that last zone was crazy", "username": "fan"},
                    {"text": "🔥", "username": "bot"},
                ]
            }
        raise AssertionError(url)

    sync.sync_connection(h.connection, call=call, now=POSTED + dt.timedelta(days=1))
    pending.refresh_from_db()
    assert pending.status == ST.APPROVED and pending.external_id == "9"
    snap = pending.snapshots.get()
    assert (snap.views, snap.likes, snap.shares, snap.good_comments) == (800, 30, 5, 1)


@override_settings(**KEYS)
def test_sync_refreshes_a_tiktok_token_and_records_errors(conf, team):
    h = handle("slf.tt", team=team)
    conn = h.connection
    conn.expires_at = timezone.now() + dt.timedelta(minutes=30)
    conn.save()
    sync.sync_connection(conn, call=FakeTikTok([]))
    conn.refresh_from_db()
    assert conn.access_token == "new" and conn.refresh_token == "r2"

    def broken(method, url, **kw):
        raise platforms.PlatformError("401: expired")

    out = sync.sync_all(call=broken)
    conn.refresh_from_db()
    assert out["errors"] == 1 and "expired" in conn.last_error


# -- connecting ----------------------------------------------------------------------------------


@pytest.fixture
def owner(team):
    p = Player.objects.create(
        game_uid=1,
        current_name_raw="ZAZA",
        display_name="SLF ZAZA",
        search_name="zaza",
        current_team=team,
    )
    p.user = user("zaza@x.com")
    p.save()
    return p


def test_connect_needs_the_app_set_up(owner):
    h = handle("slf.zaza", player=owner, connect=False)
    api = APIClient()
    api.force_authenticate(owner.user)
    r = api.post("/api/v1/socials/connect", {"handle": h.pk})
    assert r.status_code == 400 and "isn't set up" in r.json()["detail"]


@override_settings(**KEYS, FRONTEND_URL="https://tdl.test")
def test_connect_flow(owner, monkeypatch):
    h = handle("slf.zaza", player=owner, connect=False)
    stranger = user("x@x.com")
    api = APIClient()
    api.force_authenticate(stranger)
    assert api.post("/api/v1/socials/connect", {"handle": h.pk}).status_code == 403
    api.force_authenticate(owner.user)
    url = api.post("/api/v1/socials/connect", {"handle": h.pk}).json()["url"]
    q = parse_qs(urlparse(url).query)
    assert q["redirect_uri"] == ["https://tdl.test/api/v1/socials/connect/tt/callback"]
    state = q["state"][0]

    who = {"name": "someone.else"}
    monkeypatch.setattr(
        platforms,
        "exchange",
        lambda platform, code: platforms.Tokens("oid", who["name"], "sekret-xyz", "ref"),
    )
    anon = APIClient()
    r = anon.get(f"/api/v1/socials/connect/tt/callback?code=c&state={state}")
    assert r.status_code == 302 and "connect_error" in r["Location"]
    assert not SocialConnection.objects.exists()
    who["name"] = "slf.zaza"
    r = anon.get(f"/api/v1/socials/connect/tt/callback?code=c&state={state}")
    assert r["Location"] == "https://tdl.test/account?connected=TikTok"
    conn = SocialConnection.objects.get(handle=h)
    assert conn.access_token == "sekret-xyz" and conn.connected_by == owner.user
    h.refresh_from_db()
    assert h.locked
    me = api.get("/api/v1/me/socials").json()
    assert me["me"]["handles"]["tiktok"]["connected"] is True
    assert "sekret-xyz" not in str(me)  # tokens never leave the server
    bad = signing.dumps({"h": h.pk, "u": owner.user.pk}, salt="other")
    r = anon.get(f"/api/v1/socials/connect/tt/callback?code=c&state={bad}")
    assert "expired" in r["Location"]
    assert api.delete("/api/v1/socials/connect", {"handle": h.pk}).status_code == 204
    assert not SocialConnection.objects.exists()


def test_team_account_connects_by_manager_only(team, owner):
    h = handle("slf.tt", team=team, connect=False)
    boss = user("boss@x.com")
    Membership.objects.create(user=boss, team=team, role=Membership.Role.MANAGER)
    with override_settings(**KEYS):
        api = APIClient()
        api.force_authenticate(owner.user)
        assert api.post("/api/v1/socials/connect", {"handle": h.pk}).status_code == 403
        api.force_authenticate(boss)
        assert api.post("/api/v1/socials/connect", {"handle": h.pk}).status_code == 200
