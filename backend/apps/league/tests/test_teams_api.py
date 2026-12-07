"""Teams, aliases, rosters and players API."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.testing import signed_in_client
from apps.league.models import Player, ScoringRule, Season, Team, TeamAlias

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client() -> APIClient:
    client = APIClient()
    client.force_authenticate(User.objects.create_user(email="s@tdl.test", is_staff=True))
    return client


@pytest.fixture
def season() -> Season:
    return Season.objects.create(
        name="Season 1",
        slug="s1",
        is_active=True,
        scoring_rule=ScoringRule.objects.get(name="TDL default"),
    )


def test_public_team_list_and_detail(season):
    team = Team.objects.create(name="NOOBZ ESPORTS", tag="NB")
    Team.objects.create(name="Guest", is_league_member=False)
    viewer = signed_in_client()
    names = [t["name"] for t in viewer.get("/api/v1/teams").json()["results"]]
    assert names == ["NOOBZ ESPORTS"]
    assert viewer.get("/api/v1/teams?search=nb").json()["count"] == 1
    detail = viewer.get(f"/api/v1/teams/{team.slug}").json()
    assert detail["roster"] == []
    assert viewer.post("/api/v1/teams", {"name": "x"}).status_code in (401, 403, 405)


def test_staff_create_team_with_validation(staff_client):
    bad = staff_client.post(
        "/api/v1/admin/teams",
        {"name": "Cliq", "primary_color": "red", "socials": {"myspace": "https://x"}},
        format="json",
    )
    assert bad.status_code == 400
    assert set(bad.json()) == {"primary_color", "socials"}
    resp = staff_client.post(
        "/api/v1/admin/teams",
        {
            "name": "Cliq",
            "tag": "CLQ",
            "primary_color": "#ff0055",
            "socials": {"instagram": "https://instagram.com/cliq"},
        },
        format="json",
    )
    assert resp.status_code == 201, resp.content
    assert resp.json()["slug"] == "cliq" and resp.json()["primary_color"] == "#FF0055"
    assert APIClient().get("/api/v1/admin/teams").status_code == 401


def test_aliases(staff_client, season):
    team = Team.objects.create(name="Outpost 33")
    resp = staff_client.post(
        "/api/v1/admin/team-aliases",
        {"in_game_name": "OUTPOST33 ESP", "team": team.slug},
        format="json",
    )
    assert resp.status_code == 201
    dup = staff_client.post(
        "/api/v1/admin/team-aliases",
        {"in_game_name": "OUTPOST33 ESP", "team": team.slug},
        format="json",
    )
    assert dup.status_code == 400
    assert TeamAlias.resolve("OUTPOST33 ESP", season) == team


def test_rosters_and_player_admin(staff_client, season):
    team = Team.objects.create(name="NOOBZ ESPORTS")
    other = Team.objects.create(name="Cliq")
    Player.objects.create(
        game_uid=2063288734,
        current_name_raw="NB VALSI",
        display_name="NB VALSI",
        search_name="nb valsi",
    )
    resp = staff_client.post(
        "/api/v1/admin/rosters",
        {"player_uid": "2063288734", "team": team.slug, "season": "s1", "role": "IGL"},
        format="json",
    )
    assert resp.status_code == 201, resp.content
    clash = staff_client.post(
        "/api/v1/admin/rosters",
        {"player_uid": "2063288734", "team": other.slug, "season": "s1"},
        format="json",
    )
    assert clash.status_code == 400
    unknown = staff_client.post(
        "/api/v1/admin/rosters",
        {"player_uid": "999", "team": team.slug, "season": "s1"},
        format="json",
    )
    assert unknown.status_code == 400

    roster = signed_in_client().get(f"/api/v1/teams/{team.slug}").json()["roster"]
    assert roster[0]["player"]["game_uid"] == "2063288734" and roster[0]["role"] == "IGL"

    found = staff_client.get("/api/v1/admin/players?search=2063288734").json()["results"]
    assert found[0]["display_name"] == "NB VALSI"
    assert staff_client.get("/api/v1/admin/players?search=valsi").json()["count"] == 1
    pk = found[0]["id"]
    patched = staff_client.patch(
        f"/api/v1/admin/players/{pk}",
        {"display_name": "VALSI", "current_team": team.slug},
        format="json",
    )
    assert patched.status_code == 200 and patched.json()["current_team"] == team.slug


def test_team_summary_recent_form_and_by_map(season):
    import datetime as dt

    from apps.league.models import Match, MatchDay, Stage
    from apps.maps.models import Map
    from apps.results.models import TeamMatchResult

    team = Team.objects.create(name="SLF", tag="SLF")
    other = Team.objects.create(name="Other")
    stage = Stage.objects.create(season=season, name="League")
    bermuda, _ = Map.objects.get_or_create(slug="bermuda", defaults={"name": "Bermuda"})
    kalahari, _ = Map.objects.get_or_create(slug="kalahari", defaults={"name": "Kalahari"})
    placements = [(bermuda, 1, 8), (kalahari, 4, 2), (bermuda, 3, 5)]
    for day, (m, place, kills) in enumerate(placements, start=1):
        md = MatchDay.objects.create(stage=stage, number=day, date=dt.date(2026, 11, day))
        match = Match.objects.create(match_day=md, number=1, map=m, status=Match.Status.PUBLISHED)
        TeamMatchResult.objects.create(
            match=match,
            team=team,
            in_game_name="SLF",
            placement=place,
            kills=kills,
            placement_points=0,
            kill_points=kills,
            total_points=kills,
        )
        TeamMatchResult.objects.create(
            match=match,
            team=other,
            in_game_name="O",
            placement=place % 12 + 1,
            kills=0,
            placement_points=0,
            kill_points=0,
            total_points=0,
        )
    draft_day = MatchDay.objects.create(stage=stage, number=9, date=dt.date(2026, 11, 9))
    draft = Match.objects.create(match_day=draft_day, number=1, map=bermuda)
    TeamMatchResult.objects.create(
        match=draft,
        team=team,
        in_game_name="SLF",
        placement=1,
        kills=20,
        placement_points=0,
        kill_points=0,
        total_points=0,
    )

    data = signed_in_client().get(f"/api/v1/teams/{team.slug}/summary?season=s1").json()
    assert [r["placement"] for r in data["recent"]] == [1, 4, 3]  # oldest first, draft left out
    assert data["by_map"][0] == {
        "map": "bermuda",
        "name": "Bermuda",
        "played": 2,
        "avg_placement": 2.0,
        "booyahs": 1,
        "kills_per_match": 6.5,
    }
    assert data["by_map"][1]["map"] == "kalahari"
    assert signed_in_client().get("/api/v1/teams/nope/summary").status_code == 404
