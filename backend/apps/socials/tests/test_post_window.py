"""The monthly posting window: first and last posting day, and when numbers stop counting."""

import datetime as dt

import pytest

from apps.monthly import services as monthly
from apps.monthly.models import Road
from apps.socials import reach, services, sync
from apps.socials.models import PostSnapshot, SocialConnection, SocialHandle, SocialPost
from apps.socials.services import SocialError

from .test_reach import FakeTikTok
from .test_socials import NOW, caption_ok, conf, fetcher, squad, video_id  # noqa: F401

pytestmark = pytest.mark.django_db
START = dt.date(2027, 1, 11)  # a Monday; NOW is Wed 13 Jan 12:00 Lagos


def road(**kw):
    return Road.objects.create(name="Road to Feb", slug="feb", starts_on=START, **kw)


def test_window_defaults_to_the_road_dates():
    r = road()
    assert monthly.window(r) == {
        "from": START,
        "until": dt.date(2027, 2, 7),
        "counts_until": dt.date(2027, 2, 14),
    }
    r.posts_from, r.posts_until, r.counts_until = (
        dt.date(2027, 1, 12), dt.date(2027, 1, 31), dt.date(2027, 2, 3),
    )  # fmt: skip
    assert monthly.window(r)["from"] == dt.date(2027, 1, 12)


def test_tiktoks_from_before_the_window_are_refused(squad, conf):  # noqa: F811
    road(posts_from=dt.date(2027, 1, 13))
    services.set_handle("TT", "slf.zaza", player=squad["player"])
    old = video_id(dt.datetime(2027, 1, 12, 12, tzinfo=dt.UTC))
    with pytest.raises(SocialError, match="Only posts made from Wed 13 Jan"):
        services.add_post(
            squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{old}", now=NOW,
            fetch=fetcher(caption_ok()),
        )  # fmt: skip
    new = video_id(NOW - dt.timedelta(hours=1))
    post = services.add_post(
        squad["user"], f"https://www.tiktok.com/@slf.zaza/video/{new}", now=NOW,
        fetch=fetcher(caption_ok()),
    )  # fmt: skip
    assert post.status == "APPROVED"


def test_posting_closes_after_the_last_day(squad, conf):  # noqa: F811
    road(posts_until=dt.date(2027, 1, 12))
    services.set_handle("IG", "slf.zaza", player=squad["player"])
    with pytest.raises(SocialError, match="Posting closed on Tue 12 Jan"):
        services.add_post(squad["user"], "https://www.instagram.com/reel/C1a2B3c4D5e/", now=NOW)


def test_connected_accounts_skip_old_posts(squad, conf):  # noqa: F811
    road(posts_from=dt.date(2027, 1, 12))
    h = SocialHandle.objects.create(platform="TT", handle="slf.tt", team=squad["team"])
    conn = SocialConnection.objects.create(handle=h, external_id="1", access_token="t")
    tag = "#TheDevelopmentLeague"
    vids = [
        {"id": "1", "create_time": int(dt.datetime(2027, 1, 11, 12, tzinfo=dt.UTC).timestamp()),
         "video_description": tag, "view_count": 9},
        {"id": "2", "create_time": int(dt.datetime(2027, 1, 12, 12, tzinfo=dt.UTC).timestamp()),
         "video_description": tag, "view_count": 9},
    ]  # fmt: skip
    sync.sync_connection(conn, call=FakeTikTok(vids), now=NOW)
    assert list(SocialPost.objects.values_list("post_id", flat=True)) == ["2"]


def test_numbers_stop_counting_after_counts_until(squad, conf):  # noqa: F811
    r = road(counts_until=dt.date(2027, 1, 14))
    h = SocialHandle.objects.create(platform="TT", handle="slf.tt", team=squad["team"])
    SocialConnection.objects.create(handle=h, external_id="1", access_token="t")
    p = SocialPost.objects.create(
        handle=h, platform="TT", post_id="9", url="https://x.com", week=START,
        posted_at=dt.datetime(2027, 1, 13, 12, tzinfo=dt.UTC), status="APPROVED",
    )  # fmt: skip
    PostSnapshot.objects.create(
        post=p, taken_at=dt.datetime(2027, 1, 15, 5, tzinfo=dt.UTC), views=100
    )
    PostSnapshot.objects.create(
        post=p, taken_at=dt.datetime(2027, 1, 17, 5, tzinfo=dt.UTC), views=9000
    )
    assert reach.post_points(p, counts_until=None) == 4500  # 7-day window only
    assert reach.post_points(p, counts_until=dt.date(2027, 1, 14)) == 50
    assert monthly.pool(r)["tiktok"]["top"][0]["points"] == 50  # (account caps aside)


def test_staff_set_the_window_and_players_see_it(squad, conf):  # noqa: F811
    from rest_framework.test import APIClient

    from apps.accounts.models import StaffProfile, User

    road()
    staff = User.objects.create_user(email="s@x.com", password="a-Long-password-42")
    StaffProfile.objects.create(user=staff)
    c = APIClient()
    c.force_authenticate(staff)
    bad = {"posts_from": "2027-01-20", "posts_until": "2027-01-15"}
    assert c.patch("/api/v1/admin/monthly/roads/feb", bad, format="json").status_code == 400
    good = {"posts_from": "2027-01-12", "posts_until": "2027-01-31", "counts_until": "2027-02-03"}
    assert c.patch("/api/v1/admin/monthly/roads/feb", good, format="json").status_code == 200
    me = APIClient()
    me.force_authenticate(squad["user"])
    win = me.get("/api/v1/me/socials").data["settings"]["window"]
    assert str(win["from"]) == "2027-01-12" and str(win["counts_until"]) == "2027-02-03"
