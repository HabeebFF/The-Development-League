"""Age and consent: sign-up asks age and the Terms tick, Predictions and DC fees are 18+,
Create team and photo uploads need their tick boxes."""

from __future__ import annotations

import uuid

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.legal import adult_or_refused, needs_consent
from apps.accounts.models import AgeGroup, Invite, User
from apps.league.models import Team
from apps.predictions.markets import MarketError, place_bet
from apps.predictions.multiples import place_multiple

from . import test_accounts as base
from .test_accounts import PASSWORD, _google, csrf_client

pytestmark = pytest.mark.django_db
ADULT = {"age_group": "adult", "accept_terms": True}
# Shared fixtures from the accounts tests.
google_ok = base.google_ok
open_signup = base.open_signup


@pytest.fixture(autouse=True)
def checks_on(settings):
    cache.clear()  # sign-ups from other tests count towards the limit
    settings.LEGAL_CHECKS = True
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {
            **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
            "login": None,
            "signup": None,
            "invite_accept": None,
        },
    }


def _signup(**extra):
    client, csrf = csrf_client()
    body = {"email": "new@tdl.test", "password": PASSWORD, "display_name": "Newbie", **extra}
    return client, client.post("/api/v1/auth/signup", body, format="json", HTTP_X_CSRFTOKEN=csrf)


def test_signup_needs_age_and_terms(open_signup):
    _, res = _signup()
    assert res.status_code == 400
    assert {"age_group", "accept_terms"} <= set(res.json())
    _, res = _signup(age_group="adult", accept_terms=False)
    assert res.status_code == 400 and "accept_terms" in res.json()
    assert not User.objects.filter(email="new@tdl.test").exists()


def test_under_13_cannot_join(open_signup):
    _, res = _signup(age_group="under13", accept_terms=True)
    assert res.status_code == 400 and "13 or older" in res.json()["age_group"][0]


def test_teen_needs_a_guardian_then_joins_but_is_not_adult(open_signup):
    _, res = _signup(age_group="teen", accept_terms=True)
    assert res.status_code == 400 and "guardian_ok" in res.json()
    client, res = _signup(age_group="teen", accept_terms=True, guardian_ok=True)
    assert res.status_code == 201, res.content
    me = client.get("/api/v1/me").json()
    assert (me["age_group"], me["is_adult"], me["needs_consent"]) == ("teen", False, False)


def test_adult_signup_records_terms(open_signup, settings):
    client, res = _signup(**ADULT)
    assert res.status_code == 201, res.content
    user = User.objects.get(email="new@tdl.test")
    assert user.age_group == AgeGroup.ADULT and user.terms_accepted_at is not None
    assert user.terms_version == settings.TERMS_VERSION
    me = client.get("/api/v1/me").json()
    assert me["is_adult"] and not me["needs_consent"]


def test_google_signup_asks_consent_with_the_name(google_ok, open_signup):
    client, csrf = csrf_client()
    assert _google(client, csrf).json()["code"] == "needs_profile"
    res = _google(client, csrf, display_name="Gamer")
    assert res.status_code == 400 and "accept_terms" in res.json()
    res = _google(client, csrf, display_name="Gamer", **ADULT)
    assert res.status_code == 201, res.content
    assert User.objects.get(email="gamer@gmail.com").is_adult


def test_invite_signup_asks_consent():
    team = Team.objects.create(name="Wolves")
    invite = Invite.objects.create(team=team, email="inv@tdl.test")
    client, csrf = csrf_client()
    url = f"/api/v1/invites/{invite.token}"
    body = {"password": PASSWORD, "display_name": "Inv"}
    res = client.post(url, body, format="json", HTTP_X_CSRFTOKEN=csrf)
    assert res.status_code == 400 and "age_group" in res.json()
    res = client.post(url, {**body, **ADULT}, format="json", HTTP_X_CSRFTOKEN=csrf)
    assert res.status_code == 201, res.content
    assert User.objects.get(email="inv@tdl.test").is_adult


def test_older_accounts_are_asked_once_on_me(settings):
    user = User.objects.create_user(email="old@tdl.test", password=PASSWORD)
    client = APIClient()
    client.force_authenticate(user)
    assert client.get("/api/v1/me").json()["needs_consent"] is True
    bad = client.post("/api/v1/me/consent", {"age_group": "teen", "accept_terms": True})
    assert bad.status_code == 400
    ok = client.post("/api/v1/me/consent", ADULT, format="json")
    assert ok.status_code == 200 and ok.json()["needs_consent"] is False
    # New Terms: asked again.
    settings.TERMS_VERSION = "2099-01-01"
    user.refresh_from_db()
    assert needs_consent(user)


def test_checks_off_asks_nothing(settings):
    settings.LEGAL_CHECKS = False
    user = User.objects.create_user(email="x@tdl.test")
    assert not needs_consent(user) and adult_or_refused(user) is None


def test_predictions_are_18_plus():
    teen = User.objects.create_user(email="t@tdl.test", age_group=AgeGroup.TEEN)
    unknown = User.objects.create_user(email="u@tdl.test")
    for user in (teen, unknown):
        with pytest.raises(MarketError) as exc:
            place_bet(user, market_id=0, outcome_id=0, stake=10, client_key=uuid.uuid4())
        assert exc.value.code == "age_required"
        with pytest.raises(MarketError) as exc:
            place_multiple(user, picks=[], stake=10, client_key=uuid.uuid4())
        assert exc.value.code == "age_required"
    assert "Confirm your age" in adult_or_refused(unknown)
    adult = User.objects.create_user(email="a@tdl.test", age_group=AgeGroup.ADULT)
    with pytest.raises(MarketError) as exc:  # gets past the age check to the market
        place_bet(adult, market_id=0, outcome_id=0, stake=10, client_key=uuid.uuid4())
    assert exc.value.code != "age_required"


def test_bet_endpoint_says_why(settings):
    settings.PREDICTIONS_ENABLED = True
    client = APIClient()
    client.force_authenticate(User.objects.create_user(email="t@tdl.test", age_group="teen"))
    res = client.post(
        "/api/v1/predictions/bets",
        {"market": 1, "outcome": 1, "stake": 10, "client_key": str(uuid.uuid4())},
        format="json",
    )
    assert res.status_code == 403 and res.json()["code"] == "age_required"


def test_create_team_needs_the_players_agreed_tick():
    client = APIClient()
    client.force_authenticate(User.objects.create_user(email="m@tdl.test", age_group="adult"))
    res = client.post("/api/v1/me/new-team", {"name": "Lions"}, format="json")
    assert res.status_code == 400 and "players_agreed" in res.json()
