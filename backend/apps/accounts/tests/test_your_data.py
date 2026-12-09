"""Your data: download it, delete the account, turn off named visit stats, remove a photo."""

from __future__ import annotations

from datetime import timedelta
from unittest import mock

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Membership, PlayerClaim, StaffProfile, User
from apps.analytics.models import PageView
from apps.analytics.tasks import purge_old_views_task
from apps.analytics.tests.test_analytics import hit
from apps.league.models import Player, Team
from apps.league.tests.test_photo_requests import picture

pytestmark = pytest.mark.django_db
PASSWORD = "a-Long-password-42"


@pytest.fixture(autouse=True)
def _clear():
    cache.clear()


@pytest.fixture
def player_user():
    user = User.objects.create_user(email="Me@TDL.test", password=PASSWORD, display_name="ACE")
    team = Team.objects.create(name="Wolves")
    Membership.objects.create(user=user, team=team)
    Player.objects.create(
        game_uid=123, current_name_raw="ACE", display_name="ACE", search_name="ace", user=user
    )
    PlayerClaim.objects.create(user=user, game_uid=123, status=PlayerClaim.Status.APPROVED)
    return user


def as_user(user: User) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_export_has_my_data_and_no_secrets(player_user):
    hit(as_user(player_user), path="/standings")
    res = as_user(player_user).get("/api/v1/me/export")
    assert res.status_code == 200
    assert "attachment" in res["Content-Disposition"]
    body = res.json()
    assert body["account"]["email"] == "me@tdl.test"
    assert "password" not in body["account"]
    keys = set(body)
    assert any(k.startswith("accounts.membership") for k in keys)
    assert any(k.startswith("analytics.pageview") for k in keys)
    assert body["league.player.user"][0]["game_uid"] == 123


def test_delete_needs_confirm_and_password(player_user):
    c = as_user(player_user)
    assert c.post("/api/v1/me/delete", {"password": PASSWORD}).status_code == 400
    bad = c.post("/api/v1/me/delete", {"confirm": "DELETE", "password": "nope"})
    assert bad.status_code == 400 and "password" in bad.json()
    assert User.objects.get(pk=player_user.pk).is_active


def test_delete_cuts_the_account_loose_but_keeps_league_history(player_user):
    hit(as_user(player_user), path="/standings")
    res = as_user(player_user).post(
        "/api/v1/me/delete", {"confirm": "delete", "password": PASSWORD}
    )
    assert res.status_code == 204, res.content
    user = User.objects.get(pk=player_user.pk)
    assert not user.is_active and not user.has_usable_password()
    assert user.email.endswith("@deleted.invalid") and user.display_name == "Deleted user"
    player = Player.objects.get(game_uid=123)  # the stats stay
    assert player.user is None
    assert not Membership.objects.filter(user=user).exists()
    assert not PlayerClaim.objects.filter(user=user).exists()
    assert PageView.objects.count() == 1 and PageView.objects.get().user is None
    # The old email can sign up again, and the old password signs nobody in.
    login = APIClient().post(
        "/api/v1/auth/login", {"email": "me@tdl.test", "password": PASSWORD}, format="json"
    )
    assert login.status_code in (400, 403)


def test_google_accounts_delete_with_confirm_only():
    user = User.objects.create_user(email="g@tdl.test", password=None)
    assert as_user(user).post("/api/v1/me/delete", {"confirm": "DELETE"}).status_code == 204


def test_staff_cannot_delete_themselves_here():
    user = User.objects.create_user(email="s@tdl.test", password=PASSWORD)
    StaffProfile.objects.create(user=user)
    res = as_user(user).post("/api/v1/me/delete", {"confirm": "DELETE", "password": PASSWORD})
    assert res.status_code == 403


def test_analytics_switch_makes_visits_anonymous(player_user):
    c = as_user(player_user)
    assert c.get("/api/v1/me").json()["analytics_named"] is True
    hit(c, path="/standings")
    assert PageView.objects.get().user_id == player_user.pk
    assert c.patch("/api/v1/me", {"analytics_named": False}, format="json").status_code == 200
    hit(c, path="/teams")
    assert PageView.objects.get(path="/teams").user is None


def test_named_visits_become_anonymous_after_90_days(player_user):
    old = PageView.objects.create(path="/", visitor="a", device="phone", user=player_user)
    new = PageView.objects.create(path="/", visitor="b", device="phone", user=player_user)
    PageView.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=91))
    purge_old_views_task()
    old.refresh_from_db()
    new.refresh_from_db()
    assert old.user is None and new.user_id == player_user.pk


def test_player_can_remove_approved_photo(player_user):
    player = Player.objects.get()
    player.photo.save("p.png", picture(), save=True)
    c = as_user(player_user)
    with mock.patch("apps.league.tasks.photo_cutout_task.delay"):
        assert c.delete("/api/v1/me/card/photo/current").status_code == 204
    player.refresh_from_db()
    assert not player.photo
    assert c.delete("/api/v1/me/card/photo/current").status_code == 404
