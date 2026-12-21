"""Partner API: keys, levels, tournament-only keys, limits, logging, CSV and no private data."""

import datetime as dt

import pytest
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import StaffProfile, User
from apps.league.models import Match, MatchDay, Player, ScoringRule, Season, Stage, Team
from apps.partners.models import PartnerCall, PartnerKey
from apps.results.models import MatchEvent, PlayerMatchResult, TeamMatchResult, ZonePhase
from apps.results.standings import rebuild_season
from apps.scrims.models import Registration, ScrimSession
from apps.tournaments.models import Tournament

pytestmark = pytest.mark.django_db
API = "/api/partner/v1/"


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def make_key(level=PartnerKey.Level.RESULTS, **kw):
    key = PartnerKey(name=kw.pop("name", "AFC"), level=level, **kw)
    raw = key.set_key()
    key.save()
    return key, raw


def partner(raw) -> APIClient:
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return c


def season_with_match(name, slug, day_date, teams, active=False):
    rule, _ = ScoringRule.objects.get_or_create(
        name="R", defaults={"placement_points": {"1": 12, "2": 9}}
    )
    season = Season.objects.create(name=name, slug=slug, scoring_rule=rule, is_active=active)
    stage = Stage.objects.create(season=season, name="Main")
    day = MatchDay.objects.create(stage=stage, number=1, title="TDL DAY 1 8PM", date=day_date)
    match = Match.objects.create(match_day=day, number=1, status=Match.Status.PUBLISHED)
    for place, team in enumerate(teams, start=1):
        TeamMatchResult.objects.create(
            match=match, team=team, in_game_name=team.name, placement=place, kills=5 - place,
            placement_points=13 - place, kill_points=5 - place, total_points=18 - 2 * place,
        )  # fmt: skip
        for p in team.current_players:
            PlayerMatchResult.objects.create(
                match=match, player=p, team=team, raw_name=p.display_name, entity_id=p.game_uid,
                display_name=p.display_name, kills=5 - place, knocks=6 - place,
                damage_dealt=900 - place * 100,
            )  # fmt: skip
    rebuild_season(season)
    return season, match


@pytest.fixture
def data():
    teams = []
    uid = 5000
    for name in ("ALPHA", "BRAVO"):
        team = Team.objects.create(name=name, contact="+234 800 SECRET", tag=name[:3])
        team.current_players = []
        for i in range(2):
            uid += 1
            p = Player.objects.create(
                game_uid=uid, current_name_raw=f"{name}{i}", display_name=f"{name}{i}",
                search_name=f"{name}{i}".lower(), current_team=team,
            )  # fmt: skip
            team.current_players.append(p)
        teams.append(team)
    league, scrim_match = season_with_match(
        "League", "league", dt.date(2026, 12, 1), teams, active=True
    )
    cup_season, cup_match = season_with_match(
        "Cup", "cup-2026", dt.date(2026, 12, 5), list(reversed(teams))
    )
    cup = Tournament.objects.create(name="TDL Cup", slug="tdl-cup", season=cup_season)
    cup.teams.set(teams)
    MatchEvent.objects.create(
        match=scrim_match, kind=MatchEvent.Kind.KILL, source=MatchEvent.Source.DEBUGGER,
        game_time_s=120.5, actor_player=teams[0].current_players[0],
        target_player=teams[1].current_players[0], actor_team=teams[0], target_team=teams[1],
        weapon_id=635, headshot=True, x=1.0, z=2.0,
    )  # fmt: skip
    ZonePhase.objects.create(
        match=scrim_match, stage_index=1, state="STABLE", game_time_s=60,
        outer_x=0, outer_z=0, inner_x=1, inner_z=1, inner_radius=300,
    )  # fmt: skip
    night = ScrimSession.objects.create(date=dt.date(2026, 12, 1), session="8PM", max_teams=12)
    for t in teams:
        Registration.objects.create(scrim=night, team=t, status=Registration.Status.REGISTERED)
    return {
        "teams": teams,
        "scrim_match": scrim_match,
        "cup_match": cup_match,
        "cup": cup,
        "uids": [p.game_uid for t in teams for p in t.current_players],
    }


# -- keys --------------------------------------------------------------------------------------


def test_no_key_bad_key_and_paused_key_are_refused(data):
    assert APIClient().get(API + "matches").status_code in (401, 403)
    assert partner("tdl_live_nope").get(API + "matches").status_code == 401
    assert partner("abc").get(API + "matches").status_code == 401
    key, raw = make_key(active=False)
    r = partner(raw).get(API + "matches")
    assert r.status_code == 401 and "paused" in r.json()["detail"]
    key.active, key.expires_on = True, dt.date(2020, 1, 1)
    key.save()
    assert "expired" in partner(raw).get(API + "matches").json()["detail"]


def test_only_a_hash_is_stored():
    key, raw = make_key()
    assert raw not in key.key_hash and key.key_hint == raw[:13]
    assert PartnerKey.objects.filter(key_hash=key.key_hash).exists()


def test_index_lists_endpoints_and_level(data):
    _, raw = make_key()
    body = partner(raw).get(API).json()
    assert body["partner"] == "AFC" and body["level"] == "RESULTS"
    full = [e for e in body["endpoints"] if e["level"] == "Full"]
    assert full and not any(e["available"] for e in full)


# -- results level -------------------------------------------------------------------------------


def test_matches_list_detail_and_filters(data):
    _, raw = make_key()
    c = partner(raw)
    body = c.get(API + "matches").json()
    assert body["count"] == 2
    assert body["results"][0]["season"] == "cup-2026"  # newest first
    assert c.get(API + "matches", {"tournament": "tdl-cup"}).json()["count"] == 1
    assert c.get(API + "matches", {"from": "2026-12-03"}).json()["count"] == 1
    assert c.get(API + "matches", {"player": data["uids"][0]}).json()["count"] == 2
    assert c.get(API + "matches", {"updated_since": "2099-01-01T00:00:00Z"}).json()["count"] == 0
    assert c.get(API + "matches", {"from": "yesterday"}).status_code == 400
    detail = c.get(API + f"matches/{data['scrim_match'].pk}").json()
    assert detail["results"][0]["team"]["slug"] == data["teams"][0].slug
    uids = {p["game_uid"] for r in detail["results"] for p in r["players"]}
    assert uids == {str(u) for u in data["uids"]}


def test_draft_matches_are_hidden(data):
    m = data["scrim_match"]
    m.status = Match.Status.DRAFT
    m.save()
    _, raw = make_key()
    assert partner(raw).get(API + f"matches/{m.pk}").status_code == 404


def test_flat_tables_and_csv(data):
    _, raw = make_key()
    c = partner(raw)
    teams = c.get(API + "team-results").json()
    assert teams["count"] == 4 and {"placement", "total_points", "map"} <= set(teams["results"][0])
    players = c.get(API + "player-results", {"season": "league"}).json()
    assert players["count"] == 4 and players["results"][0]["placement"] in (1, 2)
    r = c.get(API + "player-results", {"format": "csv"})
    assert r.status_code == 200 and r["Content-Type"].startswith("text/csv")
    lines = r.content.decode().strip().splitlines()
    assert lines[0].startswith("match_id,date") and len(lines) == 9
    standings = c.get(API + "standings", {"format": "csv"}).content.decode()
    assert "team.slug" in standings.splitlines()[0]


def test_standings_seasons_tournaments(data):
    _, raw = make_key()
    c = partner(raw)
    st = c.get(API + "standings").json()
    assert st["season"] == "league" and st["rows"][0]["team"]["slug"] == data["teams"][0].slug
    cup = c.get(API + "standings", {"tournament": "tdl-cup"}).json()
    assert cup["rows"][0]["team"]["slug"] == data["teams"][1].slug
    seasons = c.get(API + "seasons").json()["results"]
    assert {s["slug"] for s in seasons} == {"league", "cup-2026"}
    assert next(s for s in seasons if s["slug"] == "cup-2026")["tournament"] == "tdl-cup"
    t = c.get(API + "tournaments/tdl-cup").json()
    assert t["name"] == "TDL Cup" and "keyword" not in t and t["standings"]
    assert c.get(API + "tournaments").json()["count"] == 1


def test_scrims(data):
    _, raw = make_key()
    body = partner(raw).get(API + "scrims", {"from": "2026-11-30", "to": "2026-12-02"}).json()
    night = body["results"][0]
    assert night["session"] == "8PM" and len(night["teams"]) == 2
    assert night["match_days"] == [data["scrim_match"].match_day_id]


def test_teams_players_leaders_never_leak_private_fields(data):
    alpha = data["teams"][0]
    u = User.objects.create_user(email="secret@example.com", password="a-Long-password-42")
    p = alpha.current_players[0]
    p.user = u
    p.save()
    _, raw = make_key()
    c = partner(raw)
    blobs = [
        c.get(API + "teams").content,
        c.get(API + f"teams/{alpha.slug}").content,
        c.get(API + "players").content,
        c.get(API + f"players/{p.game_uid}").content,
        c.get(API + f"matches/{data['scrim_match'].pk}").content,
    ]
    for blob in blobs:
        assert b"SECRET" not in blob and b"secret@example.com" not in blob
    me = c.get(API + f"players/{p.game_uid}").json()
    league = next(s for s in me["seasons"] if s["season"] == "league")
    assert league["matches"] == 1 and league["booyahs"] == 1 and league["kills"] == 4
    leaders = c.get(API + "leaders", {"order": "damage"}).json()["rows"]
    assert leaders[0]["damage"] == 1500 and leaders[0]["game_uid"] in {str(x) for x in data["uids"]}
    assert c.get(API + "leaders", {"order": "nope"}).status_code == 400


# -- full level ------------------------------------------------------------------------------------


def test_full_endpoints_need_a_full_key(data):
    pk = data["scrim_match"].pk
    _, results_raw = make_key()
    for part in ("events", "zones", "rotations", "tracks"):
        assert partner(results_raw).get(API + f"matches/{pk}/{part}").status_code == 403
    _, full_raw = make_key(level=PartnerKey.Level.FULL, name="AFC full")
    c = partner(full_raw)
    events = c.get(API + f"matches/{pk}/events").json()["events"]
    assert events[0]["kind"] == "KILL" and events[0]["headshot"] is True
    assert events[0]["actor"]["game_uid"] == str(data["uids"][0])
    assert c.get(API + f"matches/{pk}/zones").json()["zones"][0]["inner_radius"] == 300
    assert c.get(API + f"matches/{pk}/rotations").status_code == 200
    tracks = c.get(API + f"matches/{pk}/tracks")
    assert tracks.status_code == 200 and "players" in tracks.json()
    assert PartnerCall.objects.filter(path__endswith="/tracks", cost=20).exists()


# -- tournament-only keys --------------------------------------------------------------------------


def test_tournament_only_key_sees_only_its_tournament(data):
    key, raw = make_key(level=PartnerKey.Level.FULL)
    key.tournaments.set([data["cup"]])
    c = partner(raw)
    assert c.get(API + "matches").json()["count"] == 1
    assert c.get(API + f"matches/{data['scrim_match'].pk}").status_code == 404
    assert c.get(API + f"matches/{data['scrim_match'].pk}/events").status_code == 404
    assert c.get(API + "scrims").json()["count"] == 0
    assert [s["slug"] for s in c.get(API + "seasons").json()["results"]] == ["cup-2026"]
    assert c.get(API + "standings").json()["season"] == "cup-2026"
    assert c.get(API + "standings", {"season": "league"}).status_code == 404


# -- limits and logging ----------------------------------------------------------------------------


@override_settings(PARTNER_API_CALLS_PER_HOUR=3)
def test_hourly_limit_and_log(data):
    key, raw = make_key()
    c = partner(raw)
    for _ in range(3):
        assert c.get(API + "teams").status_code == 200
    r = c.get(API + "teams")
    assert r.status_code == 429 and int(r["Retry-After"]) > 0
    assert key.calls.count() == 4 and key.calls.filter(status=429, cost=0).count() == 1
    key.refresh_from_db()
    assert key.last_used_at is not None


# -- staff -----------------------------------------------------------------------------------------


def staff_client():
    u = User.objects.create_user(email="staff@x.com", password="a-Long-password-42")
    StaffProfile.objects.create(user=u)
    c = APIClient()
    c.force_authenticate(u)
    return c


def test_staff_make_rotate_pause_revoke(data):
    s = staff_client()
    r = s.post(
        "/api/v1/admin/partners",
        {"name": "AFC", "level": "FULL", "tournaments": ["tdl-cup"]},
        format="json",
    )
    assert r.status_code == 201
    raw, pk = r.json()["key"], r.json()["partner"]["id"]
    assert partner(raw).get(API + "matches").json()["count"] == 1
    assert "key" not in str(
        s.get("/api/v1/admin/partners").json()["partners"][0].keys() - {"key_hint"}
    )

    new = s.post(f"/api/v1/admin/partners/{pk}/rotate").json()["key"]
    assert partner(raw).get(API + "matches").status_code == 401
    assert partner(new).get(API + "matches").status_code == 200

    s.patch(f"/api/v1/admin/partners/{pk}", {"active": False}, format="json")
    assert partner(new).get(API + "teams").status_code == 401
    s.patch(f"/api/v1/admin/partners/{pk}", {"active": True}, format="json")
    usage = s.get(f"/api/v1/admin/partners/{pk}/usage").json()
    assert usage["recent"] and usage["days"]

    assert s.delete(f"/api/v1/admin/partners/{pk}").json()["state"] == "revoked"
    assert partner(new).get(API + "teams").status_code == 401


def test_non_staff_cannot_manage_keys(data):
    u = User.objects.create_user(email="fan@x.com", password="a-Long-password-42")
    c = APIClient()
    c.force_authenticate(u)
    assert c.get("/api/v1/admin/partners").status_code == 403
    _, raw = make_key()
    assert partner(raw).get("/api/v1/admin/partners").status_code in (401, 403)
