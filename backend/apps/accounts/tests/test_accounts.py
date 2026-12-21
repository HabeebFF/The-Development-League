"""Accounts: sign-in cookies, CSRF, /me, invites, members, UID claims, staff, features."""

from __future__ import annotations

import re

import pytest
from django.core import mail
from django.core.cache import cache
from django.urls import get_resolver
from rest_framework.test import APIClient

from apps.accounts.models import Invite, Membership, Plan, PlayerClaim, StaffProfile, User
from apps.league.models import Player, PlayerAlias, Team

pytestmark = pytest.mark.django_db
PASSWORD = "a-Long-password-42"


@pytest.fixture(autouse=True)
def _no_throttle(settings):
    # The throttle reads its rates at import, so the override below doesn't reach it; clear the
    # cache so sign-in attempts in one test don't count towards the next test's limit.
    cache.clear()
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {
            **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
            "login": None,
            "password_reset": None,
            "invite_accept": None,
        },
    }


def make_user(email: str, **extra) -> User:
    return User.objects.create_user(email=email, password=PASSWORD, **extra)


def as_user(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def team() -> Team:
    return Team.objects.create(name="NOOBZ ESPORTS", tag="NB")


@pytest.fixture
def superadmin() -> User:
    return User.objects.create_superuser(email="habeeb@tdl.test", password=PASSWORD)


@pytest.fixture
def staff() -> User:
    user = make_user("staff@tdl.test")
    StaffProfile.objects.create(user=user, role=StaffProfile.Role.ANALYST)
    return user


@pytest.fixture
def manager(team) -> User:
    user = make_user("manager@tdl.test")
    Membership.objects.create(user=user, team=team, role=Membership.Role.MANAGER)
    return user


# -- sign-in ----------------------------------------------------------------------------------


def csrf_client() -> tuple[APIClient, str]:
    client = APIClient(enforce_csrf_checks=True)
    resp = client.get("/api/v1/auth/csrf")
    assert resp.status_code == 204
    return client, resp.cookies["csrftoken"].value


def test_login_sets_httponly_cookies_and_me_works():
    make_user("Player@TDL.test", display_name="VALSI")
    client, csrf = csrf_client()
    resp = client.post(
        "/api/v1/auth/login",
        {"email": "player@tdl.test", "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert resp.status_code == 200, resp.content
    assert resp.json()["email"] == "player@tdl.test"
    access = resp.cookies["tdl_access"]
    assert access["httponly"] and resp.cookies["tdl_refresh"]["path"] == "/api/v1/auth/"
    assert client.get("/api/v1/me").json()["display_name"] == "VALSI"


def test_login_needs_csrf_and_right_password():
    make_user("p@tdl.test")
    client, csrf = csrf_client()
    no_csrf = client.post("/api/v1/auth/login", {"email": "p@tdl.test", "password": PASSWORD})
    assert no_csrf.status_code == 403
    wrong = client.post(
        "/api/v1/auth/login",
        {"email": "p@tdl.test", "password": "nope"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert wrong.status_code == 400


def _login(client, csrf, login, password=PASSWORD, field="login"):
    return client.post(
        "/api/v1/auth/login",
        {field: login, "password": password},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )


def test_login_with_linked_game_uid():
    user = make_user("uid@tdl.test")
    player = Player.objects.create(
        game_uid=123456789,
        current_name_raw="VALSI",
        display_name="VALSI",
        search_name="valsi",
        user=user,
    )
    PlayerAlias.objects.create(game_uid=987654321, player=player)
    client, csrf = csrf_client()
    resp = _login(client, csrf, " 123456789 ")
    assert resp.status_code == 200, resp.content
    assert resp.json()["email"] == "uid@tdl.test"
    # The old "email" field takes a UID too, and so does a second UID merged into the player.
    assert _login(client, csrf, "123456789", field="email").status_code == 200
    assert _login(client, csrf, "987654321").status_code == 200
    # Email still works.
    assert _login(client, csrf, "UID@tdl.test").status_code == 200


def test_login_with_uid_needs_a_linked_uid_and_right_password():
    make_user("uid@tdl.test")
    Player.objects.create(game_uid=111, current_name_raw="A", display_name="A", search_name="a")
    client, csrf = csrf_client()
    unlinked = _login(client, csrf, "111")
    assert unlinked.status_code == 400 and "UID" in unlinked.json()["detail"]
    assert _login(client, csrf, "222").status_code == 400
    linked = make_user("linked@tdl.test")
    Player.objects.create(
        game_uid=333, current_name_raw="B", display_name="B", search_name="b", user=linked
    )
    assert _login(client, csrf, "333", password="nope").status_code == 400
    # A Google-only account (no password) can't sign in with its UID either.
    google_only = User.objects.create_user(email="g@tdl.test", password=None)
    Player.objects.create(
        game_uid=444, current_name_raw="C", display_name="C", search_name="c", user=google_only
    )
    assert _login(client, csrf, "444", password="").status_code == 400
    assert _login(client, csrf, "").status_code == 400


def test_cookie_auth_requires_csrf_on_writes():
    make_user("p@tdl.test")
    client, csrf = csrf_client()
    client.post(
        "/api/v1/auth/login",
        {"email": "p@tdl.test", "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert client.patch("/api/v1/me", {"display_name": "Xavi"}, format="json").status_code == 403
    ok = client.patch("/api/v1/me", {"display_name": "Xavi"}, format="json", HTTP_X_CSRFTOKEN=csrf)
    assert ok.status_code == 200


def test_refresh_rotates_and_logout_revokes():
    make_user("p@tdl.test")
    client, csrf = csrf_client()
    client.post(
        "/api/v1/auth/login",
        {"email": "p@tdl.test", "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    first_refresh = client.cookies["tdl_refresh"].value
    resp = client.post("/api/v1/auth/refresh", HTTP_X_CSRFTOKEN=csrf)
    assert resp.status_code == 204
    assert client.cookies["tdl_refresh"].value != first_refresh

    # The old refresh token is dead after rotation.
    replay = APIClient(enforce_csrf_checks=True)
    replay.cookies["tdl_refresh"] = first_refresh
    replay.cookies["csrftoken"] = csrf
    assert replay.post("/api/v1/auth/refresh", HTTP_X_CSRFTOKEN=csrf).status_code == 401

    current = client.cookies["tdl_refresh"].value
    assert client.post("/api/v1/auth/logout", HTTP_X_CSRFTOKEN=csrf).status_code == 204
    again = APIClient(enforce_csrf_checks=True)
    again.cookies["tdl_refresh"] = current
    again.cookies["csrftoken"] = csrf
    assert again.post("/api/v1/auth/refresh", HTTP_X_CSRFTOKEN=csrf).status_code == 401


def test_password_reset_flow():
    user = make_user("p@tdl.test")
    client = APIClient()
    assert (
        client.post("/api/v1/auth/password-reset", {"email": "nobody@tdl.test"}).status_code == 204
    )
    assert len(mail.outbox) == 0
    assert client.post("/api/v1/auth/password-reset", {"email": "P@tdl.test"}).status_code == 204
    link = re.search(r"uid=(\S+)&token=(\S+)", mail.outbox[0].body)
    uid, token = link.group(1), link.group(2)

    weak = client.post(
        "/api/v1/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "123"},
    )
    assert weak.status_code == 400
    resp = client.post(
        "/api/v1/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "Another-long-pass-7"},
    )
    assert resp.status_code == 204
    user.refresh_from_db()
    assert user.check_password("Another-long-pass-7")
    reuse = client.post(
        "/api/v1/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "Third-long-pass-8"},
    )
    assert reuse.status_code == 400


def test_password_reset_survives_mail_outage(monkeypatch):
    """A broken mail server is logged, never a 500 (which would also reveal the account)."""
    make_user("p@tdl.test")
    cache.clear()  # earlier reset calls in the run count toward the per-IP throttle

    def boom(*args, **kwargs):
        raise OSError("mail server down")

    monkeypatch.setattr("apps.accounts.emails.send_mail", boom)
    resp = APIClient().post("/api/v1/auth/password-reset", {"email": "p@tdl.test"})
    assert resp.status_code == 204


# -- me, roles and features -------------------------------------------------------------------


def test_me_shows_roles_memberships_and_features(team, manager, staff, superadmin, settings):
    me = as_user(manager).get("/api/v1/me").json()
    assert me["staff_role"] is None
    assert me["memberships"][0]["team"]["slug"] == team.slug
    assert me["memberships"][0]["role"] == "MANAGER"
    assert "rotations.view" in me["features"]

    assert as_user(staff).get("/api/v1/me").json()["staff_role"] == "ANALYST"
    admin = as_user(superadmin).get("/api/v1/me").json()
    assert admin["staff_role"] == "SUPER_ADMIN" and admin["is_super_admin"]

    outsider = make_user("x@tdl.test")
    # While the site is public everyone can open replays and rotations.
    assert as_user(outsider).get("/api/v1/me").json()["features"] == ["rotations.view"]
    settings.PUBLIC_SITE = False
    assert as_user(outsider).get("/api/v1/me").json()["features"] == []


def test_new_league_teams_get_the_league_plan():
    team = Team.objects.create(name="SAGE UNITED")
    assert team.plan.code == Plan.LEAGUE_TEAM
    outside = Team.objects.create(name="Guest", is_league_member=False)
    assert outside.plan is None


def test_feature_gating_follows_the_plan(team, manager):
    assert manager.has_feature("zone_analysis")
    basic = Plan.objects.create(code="external_basic", name="Basic")
    team.plan = basic
    team.save()
    assert not manager.has_feature("zone_analysis")


# -- invites ----------------------------------------------------------------------------------


def test_manager_invites_player_who_signs_up(team, manager, django_capture_on_commit_callbacks):
    client = as_user(manager)
    with django_capture_on_commit_callbacks(execute=True):
        resp = client.post(
            f"/api/v1/teams/{team.slug}/invites", {"email": "New@Player.test"}, format="json"
        )
    assert resp.status_code == 201, resp.content
    token = Invite.objects.get().token
    assert token in mail.outbox[0].body
    assert resp.json()["link"] == f"http://localhost:3000/invite/{token}"

    anon = APIClient()
    info = anon.get(f"/api/v1/invites/{token}").json()
    assert info["team"]["name"] == team.name and info["account_exists"] is False

    missing_pw = anon.post(f"/api/v1/invites/{token}", {}, format="json")
    assert missing_pw.status_code == 400
    resp = anon.post(
        f"/api/v1/invites/{token}",
        {"password": PASSWORD, "display_name": "Jay"},
        format="json",
    )
    assert resp.status_code == 201, resp.content
    assert "tdl_access" in resp.cookies
    user = User.objects.get(email="new@player.test")
    assert Membership.objects.get(user=user).role == "PLAYER"
    assert anon.post(f"/api/v1/invites/{token}", {"password": PASSWORD}).status_code == 400


def test_existing_account_accepts_while_signed_in(team, manager):
    existing = make_user("old@tdl.test")
    invite = Invite.objects.create(team=team, email="old@tdl.test", invited_by=manager)
    assert (
        APIClient().post(f"/api/v1/invites/{invite.token}", {"password": PASSWORD}).status_code
        == 400
    )
    other = make_user("other@tdl.test")
    assert as_user(other).post(f"/api/v1/invites/{invite.token}").status_code == 403
    resp = as_user(existing).post(f"/api/v1/invites/{invite.token}")
    assert resp.status_code == 200
    assert resp.json()["memberships"][0]["team"]["slug"] == team.slug


def test_only_staff_invite_managers_and_revoke(team, manager, staff):
    resp = as_user(manager).post(
        f"/api/v1/teams/{team.slug}/invites",
        {"email": "boss@tdl.test", "role": "MANAGER"},
        format="json",
    )
    assert resp.status_code == 400
    resp = as_user(staff).post(
        f"/api/v1/teams/{team.slug}/invites",
        {"email": "boss@tdl.test", "role": "MANAGER"},
        format="json",
    )
    assert resp.status_code == 201
    invite_id = resp.json()["id"]
    assert (
        as_user(manager).delete(f"/api/v1/teams/{team.slug}/invites/{invite_id}").status_code == 204
    )
    assert not Invite.objects.get(pk=invite_id).is_open
    listed = as_user(manager).get(f"/api/v1/teams/{team.slug}/invites").json()
    rows = listed["results"] if isinstance(listed, dict) else listed
    assert rows[0]["link"] is None


def test_players_and_outsiders_cannot_invite(team):
    player = make_user("pl@tdl.test")
    Membership.objects.create(user=player, team=team)
    other_team = Team.objects.create(name="Cliq")
    other_manager = make_user("om@tdl.test")
    Membership.objects.create(user=other_manager, team=other_team, role="MANAGER")
    for user in (player, other_manager):
        resp = as_user(user).post(
            f"/api/v1/teams/{team.slug}/invites", {"email": "a@b.test"}, format="json"
        )
        assert resp.status_code == 403


# -- members ----------------------------------------------------------------------------------


def test_members_list_and_last_manager_guard(team, manager, staff):
    player = make_user("pl@tdl.test")
    pm = Membership.objects.create(user=player, team=team)
    assert len(as_user(player).get(f"/api/v1/teams/{team.slug}/members").json()["results"]) == 2
    assert as_user(player).delete(f"/api/v1/teams/{team.slug}/members/{pm.pk}").status_code == 403

    own = Membership.objects.get(user=manager)
    resp = as_user(manager).delete(f"/api/v1/teams/{team.slug}/members/{own.pk}")
    assert resp.status_code == 400  # last manager

    promote = as_user(manager).patch(
        f"/api/v1/teams/{team.slug}/members/{pm.pk}", {"role": "MANAGER"}, format="json"
    )
    assert promote.status_code == 400  # only staff promote
    assert (
        as_user(staff)
        .patch(f"/api/v1/teams/{team.slug}/members/{pm.pk}", {"role": "MANAGER"}, format="json")
        .status_code
        == 200
    )
    assert as_user(manager).delete(f"/api/v1/teams/{team.slug}/members/{own.pk}").status_code == 204
    own.refresh_from_db()
    assert own.is_active is False
    assert as_user(manager).get("/api/v1/me").json()["memberships"] == []


# -- game UID claims --------------------------------------------------------------------------


def test_uid_links_straight_away(staff, team):
    Player.objects.create(
        game_uid=2063288734,
        current_name_raw="NBㅤVALSI",
        display_name="NB VALSI",
        search_name="nb valsi",
    )
    user = make_user("valsi@tdl.test")
    resp = as_user(user).post("/api/v1/me/link-uid", {"game_uid": "2063288734"}, format="json")
    assert resp.status_code == 201
    assert resp.json()["status"] == "APPROVED" and resp.json()["reviewed_by"] is None
    me = as_user(user).get("/api/v1/me").json()
    assert me["player"] == {"game_uid": "2063288734", "display_name": "NB VALSI", "photo": None}
    assert me["pending_uid_claim"] is None
    assert as_user(user).get("/api/v1/admin/player-claims").status_code == 403

    linked = as_user(staff).get("/api/v1/admin/player-claims?status=APPROVED").json()["results"]
    assert linked[0]["player_name"] == "NB VALSI"

    thief = make_user("thief@tdl.test")
    taken = as_user(thief).post("/api/v1/me/link-uid", {"game_uid": "2063288734"}, format="json")
    assert taken.status_code == 201 and taken.json()["status"] == "PENDING"  # staff decide
    assert Player.objects.get(game_uid=2063288734).user == user


def test_uid_for_unknown_player_creates_one():
    user = make_user("new@tdl.test", display_name="Newbie")
    as_user(user).post("/api/v1/me/link-uid", {"game_uid": "123456789"}, format="json")
    assert Player.objects.get(game_uid=123456789).user == user
    assert PlayerClaim.objects.get().status == PlayerClaim.Status.APPROVED


def test_staff_unlink_a_uid_that_isnt_theirs(staff):
    user = make_user("faker@tdl.test")
    as_user(user).post("/api/v1/me/link-uid", {"game_uid": "555000111"}, format="json")
    claim = PlayerClaim.objects.get()
    assert as_user(user).post(f"/api/v1/admin/player-claims/{claim.pk}/unlink").status_code == 403
    resp = as_user(staff).post(f"/api/v1/admin/player-claims/{claim.pk}/unlink")
    assert resp.status_code == 200, resp.content
    assert Player.objects.get(game_uid=555000111).user is None
    claim.refresh_from_db()
    assert claim.status == PlayerClaim.Status.REJECTED and claim.reviewed_by == staff
    # The real owner can now link it.
    owner = make_user("owner@tdl.test")
    ok = as_user(owner).post("/api/v1/me/link-uid", {"game_uid": "555000111"}, format="json")
    assert ok.json()["status"] == "APPROVED"
    assert as_user(staff).post(f"/api/v1/admin/player-claims/{claim.pk}/unlink").status_code == 400


def test_a_claim_on_a_taken_uid_waits_for_staff(staff):
    first, second = make_user("a@tdl.test"), make_user("b@tdl.test")
    as_user(first).post("/api/v1/me/link-uid", {"game_uid": "777"}, format="json")
    # Both asked at once: the second claim arrived before the first was linked.
    claim = PlayerClaim.objects.create(user=second, game_uid=777)
    from apps.accounts.views import link_claim

    assert link_claim(claim) is False
    claim.refresh_from_db()
    assert claim.status == PlayerClaim.Status.PENDING
    resp = as_user(staff).post(f"/api/v1/admin/player-claims/{claim.pk}/approve")
    assert resp.status_code == 400
    assert as_user(staff).post(f"/api/v1/admin/player-claims/{claim.pk}/reject").status_code == 200


# -- staff management -------------------------------------------------------------------------


def test_only_super_admin_manages_staff(superadmin, staff):
    target = make_user("analyst@tdl.test")
    assert as_user(staff).get("/api/v1/admin/staff").status_code == 403
    resp = as_user(superadmin).post(
        "/api/v1/admin/staff", {"email": "Analyst@tdl.test", "role": "ANALYST"}, format="json"
    )
    assert resp.status_code == 201, resp.content
    assert target.is_league_staff
    profile_id = resp.json()["id"]
    assert as_user(superadmin).delete(f"/api/v1/admin/staff/{profile_id}").status_code == 204
    assert not User.objects.get(pk=target.pk).is_league_staff


# -- every endpoint declares its permissions --------------------------------------------------


def test_every_api_view_declares_permission_classes():
    missing = []

    def walk(patterns, prefix=""):
        for p in patterns:
            if hasattr(p, "url_patterns"):
                walk(p.url_patterns, prefix + str(p.pattern))
                continue
            view = getattr(p.callback, "cls", None)
            if view is None or not (prefix + str(p.pattern)).startswith("api/"):
                continue
            declared = any(
                "permission_classes" in vars(k)
                for k in view.__mro__[:-1]
                if k.__module__.startswith(("apps.", "common."))
            )
            if not declared:
                missing.append(prefix + str(p.pattern))

    walk(get_resolver().url_patterns)
    assert missing == []


# -- "Do you play in the league?" and Continue with Google ---------------------------------------


@pytest.fixture
def open_signup(settings):
    settings.PUBLIC_SIGNUP = True
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {
            **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
            "login": None,
            "signup": None,
        },
    }


def test_signup_with_a_game_uid_links_the_player(open_signup):
    client, csrf = csrf_client()
    body = {"email": "p1@tdl.test", "password": PASSWORD, "display_name": "Viper"}
    bad = client.post(
        "/api/v1/auth/signup", {**body, "game_uid": "12ab"}, format="json", HTTP_X_CSRFTOKEN=csrf
    )
    assert bad.status_code == 400 and "game_uid" in bad.json()
    ok = client.post(
        "/api/v1/auth/signup", {**body, "game_uid": " 5550001 "}, format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )  # fmt: skip
    assert ok.status_code == 201, ok.content
    claim = PlayerClaim.objects.get(user__email="p1@tdl.test")
    assert (claim.game_uid, claim.status) == (5550001, PlayerClaim.Status.APPROVED)
    me = client.get("/api/v1/me").json()
    assert me["pending_uid_claim"] is None
    assert me["player"] == {"game_uid": "5550001", "display_name": "Viper", "photo": None}


def test_signup_refuses_a_uid_someone_already_has(open_signup):
    owner = make_user("owner@tdl.test")
    Player.objects.create(
        game_uid=42, current_name_raw="X", display_name="X", search_name="x", user=owner
    )
    client, csrf = csrf_client()
    res = client.post(
        "/api/v1/auth/signup",
        {"email": "p2@tdl.test", "password": PASSWORD, "display_name": "Copy", "game_uid": "42"},
        format="json", HTTP_X_CSRFTOKEN=csrf,
    )  # fmt: skip
    assert res.status_code == 400 and "already linked" in res.json()["game_uid"][0]


@pytest.fixture
def google_ok(settings, monkeypatch):
    """Google's answer for a good token; tests change it to see refusals."""
    from django.core.cache import cache

    from apps.accounts import google

    cache.clear()  # sign-in attempts from earlier tests count towards the login limit

    settings.GOOGLE_CLIENT_ID = "cid.apps.googleusercontent.com"
    info = {
        "aud": "cid.apps.googleusercontent.com",
        "iss": "https://accounts.google.com",
        "email": "Gamer@Gmail.com",
        "email_verified": "true",
        "name": "Gamer Person",
        "sub": "1234",
    }
    seen = []

    def fake(credential):
        seen.append(credential)
        return dict(info)

    monkeypatch.setattr(google, "fetch_tokeninfo", fake)
    return info


def _google(client, csrf, **body):
    return client.post(
        "/api/v1/auth/google", {"credential": "x" * 40, **body}, format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )  # fmt: skip


def test_google_is_hidden_until_a_client_id_is_set(settings):
    settings.GOOGLE_CLIENT_ID = ""
    client, csrf = csrf_client()
    assert _google(client, csrf).status_code == 404
    assert client.get("/api/v1/site").json()["google_client_id"] is None


def test_google_signs_in_an_existing_account(google_ok):
    user = make_user("gamer@gmail.com")
    client, csrf = csrf_client()
    assert client.get("/api/v1/site").json()["google_client_id"] == google_ok["aud"]
    res = _google(client, csrf)
    assert res.status_code == 200, res.content
    assert res.cookies["tdl_access"]["httponly"]
    assert client.get("/api/v1/me").json()["id"] == user.pk


def test_google_needs_csrf(google_ok):
    make_user("gamer@gmail.com")
    client, _ = csrf_client()
    assert client.post("/api/v1/auth/google", {"credential": "x" * 40}).status_code == 403


def test_google_sign_up_asks_for_a_name_then_makes_the_account(google_ok, open_signup):
    team = Team.objects.create(name="Wolves")
    Invite.objects.create(team=team, email="gamer@gmail.com")
    client, csrf = csrf_client()
    first = _google(client, csrf)
    assert first.status_code == 200
    assert first.json() == {
        "code": "needs_profile",
        "email": "gamer@gmail.com",
        "name": "Gamer Person",
    }
    assert not User.objects.filter(email="gamer@gmail.com").exists()

    res = _google(client, csrf, display_name="Gamer", game_uid="777")
    assert res.status_code == 201, res.content
    user = User.objects.get(email="gamer@gmail.com")
    assert not user.has_usable_password()
    assert PlayerClaim.objects.get(user=user).game_uid == 777
    # Google checked the email, so the team's invite to it is accepted.
    assert Membership.objects.filter(user=user, team=team, is_active=True).exists()
    assert Invite.objects.get(team=team).accepted_at is not None


def test_google_without_public_signup_only_signs_in(google_ok, settings):
    settings.PUBLIC_SIGNUP = False
    client, csrf = csrf_client()
    res = _google(client, csrf, display_name="Gamer")
    assert res.status_code == 400 and res.json()["code"] == "no_account"
    assert not User.objects.filter(email="gamer@gmail.com").exists()


@pytest.mark.parametrize(
    "change",
    [
        {"aud": "someone-else.apps.googleusercontent.com"},
        {"iss": "https://evil.example"},
        {"email_verified": "false"},
        {"email": ""},
    ],
)
def test_google_refuses_tokens_that_are_not_for_us(google_ok, open_signup, change):
    google_ok.update(change)
    make_user("gamer@gmail.com")
    client, csrf = csrf_client()
    res = _google(client, csrf)
    assert res.status_code == 400
    assert "tdl_access" not in res.cookies


def test_google_refuses_switched_off_accounts(google_ok):
    make_user("gamer@gmail.com", is_active=False)
    client, csrf = csrf_client()
    assert _google(client, csrf).status_code == 403


def test_waiting_uids_link_when_this_ships():
    import importlib

    from django.apps import apps

    waiting = make_user("waiting@tdl.test", display_name="Waiter")
    PlayerClaim.objects.create(user=waiting, game_uid=4242)
    owner, late = make_user("owner2@tdl.test"), make_user("late@tdl.test")
    Player.objects.create(
        game_uid=99, current_name_raw="X", display_name="X", search_name="x", user=owner
    )
    PlayerClaim.objects.create(user=late, game_uid=99)
    importlib.import_module("apps.accounts.migrations.0004_link_waiting_uids").forwards(apps, None)
    assert Player.objects.get(game_uid=4242).user == waiting
    assert PlayerClaim.objects.get(user=late).status == PlayerClaim.Status.PENDING


# -- changing your display name ---------------------------------------------------------------


def test_fan_renames_from_my_account():
    fan = make_user("fan@tdl.test", display_name="OLD NAME")
    client = as_user(fan)
    res = client.patch("/api/v1/me", {"display_name": "  New   Name "}, format="json")
    assert res.status_code == 200, res.data
    assert res.data["display_name"] == "New Name"
    assert res.data["display_name_next_change"] is not None
    fan.refresh_from_db()
    assert fan.display_name == "New Name" and fan.display_name_changed_at is not None


def test_rename_checks_length_and_taken_names():
    make_user("a@tdl.test", display_name="KING SLAYER")
    client = as_user(make_user("b@tdl.test", display_name="B"))
    for bad in ["x", "y" * 31, "king slayer"]:
        res = client.patch("/api/v1/me", {"display_name": bad}, format="json")
        assert res.status_code == 400, bad
        assert "display_name" in res.data


def test_fans_cannot_pose_as_staff(staff):
    staff.display_name = "TDL ANALYST"
    staff.save()
    client = as_user(make_user("fan@tdl.test", display_name="FAN"))
    for bad in ["tdl analyst", "TDL Staff", "Official TDL", "admin_joe"]:
        res = client.patch("/api/v1/me", {"display_name": bad}, format="json")
        assert res.status_code == 400, bad
    # Staff can use those words for themselves.
    res = as_user(staff).patch("/api/v1/me", {"display_name": "TDL Staff Desk"}, format="json")
    assert res.status_code == 200, res.data


def test_rename_once_a_week(staff):
    from datetime import timedelta

    from django.utils import timezone

    fan = make_user("fan@tdl.test", display_name="FIRST")
    client = as_user(fan)
    assert client.patch("/api/v1/me", {"display_name": "SECOND"}, format="json").status_code == 200
    res = client.patch("/api/v1/me", {"display_name": "THIRD"}, format="json")
    assert res.status_code == 400 and "7 days" in str(res.data["display_name"])
    # Saving the same name (or only the language) still works while waiting.
    assert client.patch("/api/v1/me", {"display_name": "SECOND"}, format="json").status_code == 200
    week_ago = timezone.now() - timedelta(days=8)
    User.objects.filter(pk=fan.pk).update(display_name_changed_at=week_ago)
    fan.refresh_from_db()
    assert client.patch("/api/v1/me", {"display_name": "THIRD"}, format="json").status_code == 200
    # Staff aren't held to the wait.
    staff_client = as_user(staff)
    for name in ["S ONE", "S TWO"]:
        res = staff_client.patch("/api/v1/me", {"display_name": name}, format="json")
        assert res.status_code == 200, res.data


def test_signup_refuses_reserved_names(open_signup):
    client, csrf = csrf_client()
    res = client.post(
        "/api/v1/auth/signup",
        {"email": "new@tdl.test", "password": PASSWORD, "display_name": "TDL Admin"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert res.status_code == 400 and "display_name" in res.data
