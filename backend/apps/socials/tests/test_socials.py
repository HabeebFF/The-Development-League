"""Socials: handles, post links, TikTok checks, the staff queue and weekly counts."""

import datetime as dt

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Membership, StaffProfile, User
from apps.league.models import Player, Team
from apps.socials import services
from apps.socials.models import Platform, SocialHandle, SocialPost, SocialSettings
from apps.socials.services import SocialError

pytestmark = pytest.mark.django_db
ST = SocialPost.Status
# Wed 2027-01-13 12:00 Lagos (11:00 UTC): week of Mon 2027-01-11.
NOW = dt.datetime(2027, 1, 13, 11, 0, tzinfo=dt.UTC)
WEEK = dt.date(2027, 1, 11)


def video_id(moment: dt.datetime) -> str:
    return str((int(moment.timestamp()) << 32) + 12345)


VID = video_id(NOW - dt.timedelta(hours=3))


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
def squad():
    team = Team.objects.create(name="SLF", slug="slf")
    other = Team.objects.create(name="CLIQ", slug="cliq")
    p = Player.objects.create(
        game_uid=1, current_name_raw="ZAZA", display_name="SLF ZAZA", search_name="zaza",
        current_team=team,
    )  # fmt: skip
    u = user("zaza@x.com")
    p.user = u
    p.save()
    manager = user("boss@x.com")
    Membership.objects.create(user=manager, team=team, role=Membership.Role.MANAGER)
    return {"team": team, "other": other, "player": p, "user": u, "manager": manager}


def caption_ok():
    return {"title": "Clutch 1v3 #TheDevelopmentLeague @tdl.tt", "author_unique_id": "slf.zaza"}


def fetcher(data):
    return lambda url: data


# -- parsing -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "platform", "post_id"),
    [
        (f"https://www.tiktok.com/@slf.zaza/video/{VID}?is_from_webapp=1", "TT", VID),
        (f"tiktok.com/@SLF.ZAZA/video/{VID}", "TT", VID),
        ("https://www.instagram.com/reel/C1a2B3c4D5e/?igsh=xyz", "IG", "C1a2B3c4D5e"),
        ("instagram.com/p/C1a2B3c4D5e", "IG", "C1a2B3c4D5e"),
        ("https://www.instagram.com/slf.zaza/reel/C1a2B3c4D5e/", "IG", "C1a2B3c4D5e"),
    ],
)
def test_links_are_read(raw, platform, post_id):
    link = services.parse_link(raw)
    assert (link.platform, link.post_id) == (platform, post_id)


def test_short_tiktok_links_are_followed():
    full = f"https://www.tiktok.com/@slf.zaza/video/{VID}"
    link = services.parse_link("https://vm.tiktok.com/ZMabc/", resolve=lambda url: full)
    assert link.post_id == VID and link.author == "slf.zaza"


@pytest.mark.parametrize(
    "raw",
    ["https://youtube.com/watch?v=1", "https://www.instagram.com/stories/x/123/", "", "hello"],
)
def test_other_links_are_refused(raw):
    with pytest.raises(SocialError):
        services.parse_link(raw)


def test_tiktok_ids_carry_the_upload_time():
    assert services.tiktok_time(VID) == (NOW - dt.timedelta(hours=3)).replace(microsecond=0)
    assert services.tiktok_time("123") is None


def test_hashtag_and_mention_need_whole_words():
    assert services.has_hashtag("go #TheDevelopmentLeague!", "thedevelopmentleague")
    assert not services.has_hashtag("#thedevelopmentleague2", "thedevelopmentleague")
    assert services.has_mention("thanks @tdl.tt", "tdl.tt")
    assert not services.has_mention("thanks @tdl.ttx", "tdl.tt")


def test_weeks_run_monday_to_sunday_in_lagos():
    sunday_late = dt.datetime(2027, 1, 17, 22, 30, tzinfo=dt.UTC)  # 23:30 Sunday in Lagos
    monday_early = dt.datetime(2027, 1, 17, 23, 30, tzinfo=dt.UTC)  # 00:30 Monday in Lagos
    assert services.week_of(sunday_late) == WEEK
    assert services.week_of(monday_early) == WEEK + dt.timedelta(days=7)
    assert services.open_weeks(NOW) == [WEEK]
    assert services.open_weeks(monday_early) == [WEEK + dt.timedelta(days=7), WEEK]


# -- handles -------------------------------------------------------------------------------------


def test_handles_are_cleaned_unique_and_lock(squad):
    h = services.set_handle("IG", "https://instagram.com/SLF.Zaza/", player=squad["player"])
    assert h.handle == "slf.zaza"
    with pytest.raises(SocialError, match="already registered"):
        services.set_handle("IG", "@slf.zaza", team=squad["team"])
    h.locked = True
    h.save()
    with pytest.raises(SocialError, match="locked"):
        services.set_handle("IG", "new.name", player=squad["player"])
    assert services.set_handle("IG", "new.name", player=squad["player"], staff=True).handle == (
        "new.name"
    )
    with pytest.raises(SocialError):
        services.clean_handle("bad name!")


# -- adding posts ----------------------------------------------------------------------------------


def test_a_good_tiktok_is_approved_by_the_site(squad, conf):
    services.set_handle("TT", "slf.zaza", player=squad["player"])
    post = services.add_post(
        squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{VID}", now=NOW,
        fetch=fetcher(caption_ok()),
    )  # fmt: skip
    assert post.status == ST.APPROVED and post.checked_by == "SITE" and post.week == WEEK
    assert SocialHandle.objects.get(handle="slf.zaza").locked
    with pytest.raises(SocialError, match="already been added"):
        services.add_post(
            squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{VID}", now=NOW,
            fetch=fetcher(caption_ok()),
        )  # fmt: skip


def test_a_tiktok_without_the_tag_is_rejected_with_the_reason(squad, conf):
    services.set_handle("TT", "slf.zaza", player=squad["player"])
    post = services.add_post(
        squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{VID}", now=NOW,
        fetch=fetcher({"title": "Clutch #thedevelopmentleague", "author_unique_id": "slf.zaza"}),
    )  # fmt: skip
    assert post.status == ST.REJECTED and "doesn't tag @tdl.tt" in post.reason
    # Fixed and added again: the rejected row makes way.
    again = services.add_post(
        squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{VID}", now=NOW,
        fetch=fetcher(caption_ok()),
    )  # fmt: skip
    assert again.status == ST.APPROVED and SocialPost.objects.count() == 1


def test_tiktok_down_or_no_tdl_handle_goes_to_staff(squad):
    services.set_handle("TT", "slf.zaza", player=squad["player"])
    post = services.add_post(
        squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{VID}", now=NOW,
        fetch=fetcher(None),
    )  # fmt: skip
    assert post.status == ST.PENDING and "couldn't be reached" in post.reason
    other = video_id(NOW - dt.timedelta(hours=1))
    post2 = services.add_post(
        squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{other}", now=NOW,
        fetch=fetcher({"title": "#thedevelopmentleague", "author_unique_id": "slf.zaza"}),
    )  # fmt: skip
    assert post2.status == ST.PENDING  # TDL's TikTok handle isn't set yet


def test_old_videos_and_other_peoples_videos_are_refused(squad, conf):
    services.set_handle("TT", "slf.zaza", player=squad["player"])
    old = video_id(NOW - dt.timedelta(days=10))
    with pytest.raises(SocialError, match="wasn't posted this week"):
        services.add_post(
            squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{old}", now=NOW,
            fetch=fetcher(caption_ok()),
        )  # fmt: skip
    with pytest.raises(SocialError, match="from @someone"):
        services.add_post(
            squad["user"], f"https://www.tiktok.com/@someone/video/{VID}", now=NOW,
            fetch=fetcher(caption_ok()),
        )  # fmt: skip


def test_instagram_waits_for_staff(squad, conf):
    with pytest.raises(SocialError, match="Add the Instagram handle"):
        services.add_post(squad["user"], "https://instagram.com/reel/C1a2B3c4D5e/", now=NOW)
    services.set_handle("IG", "slf.zaza", player=squad["player"])
    post = services.add_post(squad["user"], "https://instagram.com/reel/C1a2B3c4D5e/", now=NOW)
    assert post.status == ST.PENDING and post.week == WEEK
    staff = user("staff@x.com", staff=True)
    with pytest.raises(SocialError, match="Say why"):
        services.review(post, staff, approve=False)
    services.review(post, staff, approve=True)
    post.refresh_from_db()
    assert post.status == ST.APPROVED and post.checked_by == "STAFF"


def test_last_week_only_on_mondays(squad, conf):
    services.set_handle("IG", "slf.zaza", player=squad["player"])
    with pytest.raises(SocialError, match="only be added for this week"):
        services.add_post(
            squad["user"], "https://instagram.com/p/C1a2B3c4D5e/", now=NOW,
            week=WEEK - dt.timedelta(days=7),
        )  # fmt: skip
    monday = dt.datetime(2027, 1, 18, 9, 0, tzinfo=dt.UTC)
    post = services.add_post(
        squad["user"], "https://instagram.com/p/C1a2B3c4D5e/", now=monday, week=WEEK
    )
    assert post.week == WEEK


def test_team_posts_need_the_manager_or_a_linked_player(squad, conf):
    services.set_handle("IG", "slf.esports", team=squad["team"])
    stranger = user("x@x.com")
    with pytest.raises(SocialError, match="manager and linked players"):
        services.add_post(stranger, "https://instagram.com/p/C1a2B3c4D5e/", team=squad["team"])
    post = services.add_post(
        squad["manager"], "https://instagram.com/p/C1a2B3c4D5e/", team=squad["team"], now=NOW
    )
    assert post.handle.team == squad["team"]
    with pytest.raises(SocialError, match="Link your game UID"):
        services.add_post(squad["manager"], "https://instagram.com/p/Z1a2B3c4D5e/", now=NOW)


# -- counting ------------------------------------------------------------------------------------


def _approved(handle, n, platform, week=WEEK):
    for i in range(n):
        SocialPost.objects.create(
            handle=handle, platform=platform, post_id=f"{platform}{handle.pk}{i}{week}",
            url="https://x.com", week=week, status=ST.APPROVED,
        )  # fmt: skip


def test_a_post_is_both_platforms_and_extra_posts_dont_count(squad):
    ig = services.set_handle("IG", "slf.esports", team=squad["team"])
    tt = services.set_handle("TT", "slf.esports", team=squad["team"])
    _approved(ig, 5, "IG")
    _approved(tt, 1, "TT")
    week = services.progress("team", squad["team"].pk, [WEEK])[0]
    assert (week["instagram"], week["tiktok"], week["posts"]) == (5, 1, 2.0)  # (3 + 1) / 2
    assert week["target"] == 3 and not week["met"]
    pig = services.set_handle("IG", "slf.zaza", player=squad["player"])
    ptt = services.set_handle("TT", "slf.zaza", player=squad["player"])
    _approved(pig, 2, "IG")
    _approved(ptt, 2, "TT")
    me = services.progress("player", squad["player"].pk, [WEEK])[0]
    assert me["posts"] == 2.0 and me["met"]


def test_deleted_tiktoks_stop_counting(squad, conf):
    tt = services.set_handle("TT", "slf.zaza", player=squad["player"])
    _approved(tt, 2, "TT")
    assert services.recheck_tiktok([WEEK], fetch=fetcher({"missing": True})) == 2
    assert not SocialPost.objects.filter(status=ST.APPROVED).exists()


# -- API -----------------------------------------------------------------------------------------


def client(u) -> APIClient:
    c = APIClient()
    c.force_authenticate(u)
    return c


def test_my_socials_api(squad, conf):
    c = client(squad["user"])
    r = c.put("/api/v1/me/socials", {"instagram": "@SLF.Zaza", "tiktok": "slf.zaza"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["me"]["handles"]["instagram"]["handle"] == "slf.zaza"
    assert r.data["team"]["name"] == "SLF" and not r.data["can_edit_team"]
    r = c.post("/api/v1/socials/posts", {"url": "https://instagram.com/p/C1a2B3c4D5e/"})
    assert r.status_code == 201 and r.data["status"] == "PENDING"
    r = c.post("/api/v1/socials/posts", {"url": "https://youtube.com/x"})
    assert r.status_code == 400
    pk = SocialPost.objects.get().pk
    assert c.delete(f"/api/v1/socials/posts/{pk}").status_code == 204


def test_only_the_manager_edits_team_handles(squad):
    r = client(squad["user"]).put("/api/v1/teams/slf/socials", {"tiktok": "slf"}, format="json")
    assert r.status_code == 403
    r = client(squad["manager"]).put("/api/v1/teams/slf/socials", {"tiktok": "slf"}, format="json")
    assert r.status_code == 200 and r.data["handles"]["tiktok"]["handle"] == "slf"
    assert APIClient().get("/api/v1/teams/slf/socials/public").status_code == 200


def test_staff_queue_review_and_settings(squad, conf):
    services.set_handle("IG", "slf.zaza", player=squad["player"])
    post = services.add_post(squad["user"], "https://instagram.com/p/C1a2B3c4D5e/")
    staff = client(user("staff@x.com", staff=True))
    assert client(squad["user"]).get("/api/v1/admin/socials/queue").status_code == 403
    r = staff.get("/api/v1/admin/socials/queue")
    assert r.data["counts"]["instagram"] == 1 and r.data["results"][0]["id"] == post.pk
    r = staff.post(f"/api/v1/admin/socials/posts/{post.pk}/review", {"approve": False})
    assert r.status_code == 400
    r = staff.post(
        f"/api/v1/admin/socials/posts/{post.pk}/review", {"approve": False, "reason": "No tag"}
    )
    assert r.data["status"] == "REJECTED" and r.data["reason"] == "No tag"
    r = staff.put(
        "/api/v1/admin/socials/settings", {"tiktok_handle": "@TDL.Official"}, format="json"
    )
    assert r.data["tiktok_handle"] == "tdl.official"
    h = SocialHandle.objects.get(handle="slf.zaza")
    r = staff.put(f"/api/v1/admin/socials/handles/{h.pk}", {"handle": "zaza2"}, format="json")
    assert r.data["handle"] == "zaza2"
    assert Platform.INSTAGRAM == "IG" and timezone.now()
