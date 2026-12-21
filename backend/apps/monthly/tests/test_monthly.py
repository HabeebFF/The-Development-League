"""The Road score, its gates, seeding the 3-stage monthly tournament, groups and advancing."""

import datetime as dt

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import StaffProfile, User
from apps.league.models import Match, MatchDay, Player, ScoringRule, Season, Stage, Team
from apps.monthly import services
from apps.monthly.services import RoadError
from apps.results.models import TeamMatchResult
from apps.results.standings import rebuild_season
from apps.scrims.models import Suspension
from apps.socials.models import SocialHandle, SocialPost
from apps.tournaments import entries
from apps.tournaments.models import Entry

pytestmark = pytest.mark.django_db
START = dt.date(2027, 1, 4)  # a Monday
WEEKS = [START + dt.timedelta(days=7 * i) for i in range(4)]
NAMES = [f"T{i:02d}" for i in range(1, 17)]  # 16 teams


@pytest.fixture
def lg():
    rule = ScoringRule.objects.create(
        name="R", placement_points={str(i): 17 - i for i in range(1, 17)}
    )
    season = Season.objects.create(name="League", slug="league", scoring_rule=rule, is_active=True)
    stage = Stage.objects.create(season=season, name="Scrims")
    teams = {n: Team.objects.create(name=n, slug=n.lower()) for n in NAMES}
    uid = 1000
    for n in NAMES:
        for i in range(4):
            uid += 1
            Player.objects.create(
                game_uid=uid, current_name_raw=f"{n}p{i}", display_name=f"{n}p{i}",
                search_name=f"{n}p{i}".lower(), current_team=teams[n],
            )  # fmt: skip
    return {"season": season, "stage": stage, "teams": teams}


def night(lg, day: dt.date, order: list[str], matches: int = 1, number: int = 1):
    md = MatchDay.objects.create(stage=lg["stage"], number=number, date=day, title=f"D{number}")
    for m in range(matches):
        match = Match.objects.create(match_day=md, number=m + 1, status=Match.Status.PUBLISHED)
        for place, name in enumerate(order, start=1):
            TeamMatchResult.objects.create(
                match=match, team=lg["teams"][name], in_game_name=name, placement=place,
                kills=2, placement_points=17 - place, kill_points=2, total_points=19 - place,
            )  # fmt: skip
    return md


def posts(owner_kw: dict, per_week: dict, handle: str):
    """Approved posts for a team or player: {week index: (instagram, tiktok)}."""
    ig = SocialHandle.objects.create(platform="IG", handle=f"{handle}.ig", **owner_kw)
    tt = SocialHandle.objects.create(platform="TT", handle=f"{handle}.tt", **owner_kw)
    for w, (n_ig, n_tt) in per_week.items():
        for h, n in ((ig, n_ig), (tt, n_tt)):
            for i in range(n):
                SocialPost.objects.create(
                    handle=h, platform=h.platform, post_id=f"{h.handle}{w}{i}",
                    url="https://x.com", week=WEEKS[w], status="APPROVED",
                )  # fmt: skip


def full_posts(team: Team):
    posts({"team": team}, {w: (3, 3) for w in range(4)}, team.slug)


@pytest.fixture
def road(lg):
    return services.create_road("Road to February", START)


def test_road_starts_on_a_monday(lg):
    with pytest.raises(RoadError, match="Monday"):
        services.create_road("Bad", START + dt.timedelta(days=1))


def test_score_parts_and_gates(lg, road):
    # T01 wins every match, T02 second; 6 matches each over two nights.
    order = NAMES[:]
    night(lg, START + dt.timedelta(days=1), order, matches=3, number=1)
    night(lg, START + dt.timedelta(days=8), order, matches=3, number=2)
    full_posts(lg["teams"]["T01"])
    posts({"team": lg["teams"]["T02"]}, {0: (3, 3), 1: (3, 3), 2: (3, 0)}, "t02")  # misses wk 4
    p = Player.objects.filter(current_team=lg["teams"]["T01"]).first()
    posts({"player": p}, {w: (2, 2) for w in range(4)}, "t01p0")
    rows = {r["team"]["name"]: r for r in services.table(road)}
    t1, t2 = rows["T01"], rows["T02"]
    assert t1["results"] == 60.0 and t1["matches"] == 6
    assert t1["team_posts"] == 12 and t1["team_score"] == 25.0
    # one of 4 best players posted all 8: average 2 of 8 -> 15 * 0.25
    assert t1["player_posts"] == 2 and t1["player_score"] == 3.8
    assert t1["eligible"] and t1["rank"] == 1 and t1["seed"]
    assert t2["weeks_met"] == 2 and not t2["gates"]["posts"]  # week 3 is only 1.5 posts
    assert not t2["eligible"] and t2["rank"] is None
    assert rows["T03"]["gates"]["matches"] and not rows["T03"]["gates"]["posts"]


def test_average_not_total_and_min_matches(lg, road):
    # T03 plays 3 matches and wins them all; T01 plays 6 placing 2nd: T03 can't set the best.
    night(
        lg,
        START + dt.timedelta(days=1),
        ["T03", "T01"] + [n for n in NAMES if n not in ("T01", "T03")],
        3,
        1,
    )
    night(
        lg,
        START + dt.timedelta(days=2),
        ["T02", "T01"] + [n for n in NAMES if n not in ("T01", "T02", "T03")],
        3,
        2,
    )
    rows = {r["team"]["name"]: r for r in services.table(road)}
    assert rows["T03"]["matches"] == 3 and not rows["T03"]["gates"]["matches"]
    assert rows["T03"]["results"] == 60.0  # capped at the weight
    assert rows["T01"]["average"] == 17.0  # 2nd every time: 15 + 2
    assert rows["T02"]["average"] == 17.0  # 3rd (16) then 1st (18)
    assert rows["T01"]["results"] == 60.0  # 17 is the best average of teams with 6+ matches
    assert rows["T04"]["results"] == round(15.5 / 17 * 60, 1)  # 4th (15) then 3rd (16)


def test_matches_outside_the_road_and_tournament_matches_dont_count(lg, road):
    night(lg, START - dt.timedelta(days=2), NAMES, matches=2, number=1)
    rows = {r["team"]["name"]: r for r in services.table(road)}
    assert rows["T01"]["matches"] == 0


def test_suspended_and_small_rosters_cant_be_seeds(lg, road):
    team = lg["teams"]["T05"]
    Suspension.objects.create(team=team, reason="x")
    Player.objects.filter(current_team=lg["teams"]["T06"]).first().delete()
    rows = {r["team"]["name"]: r for r in services.table(road)}
    assert not rows["T05"]["gates"]["not_suspended"]
    assert not rows["T06"]["gates"]["roster"]


def test_prize_split_adds_up_and_scales():
    rows = services.prize_rows(1_000_000)
    assert sum(r["cash"] for r in rows) == 1_000_000
    assert rows[0] == {"key": "place:1", "label": "1st", "cash": 350_000, "dc": 300_000}
    cash = {r["key"]: r["cash"] for r in rows}
    assert (cash["place:3"], cash["mvp"], cash["top_kills"], cash["best_igl"]) == (
        130_000, 60_000, 50_000, 40_000,
    )  # fmt: skip
    dc = {r["key"]: r["dc"] for r in rows}
    assert (dc["place:7-12"], dc["semi_out"], dc["qual:4-6"], dc["qual_played"]) == (
        30_000, 15_000, 5_000, 2_000,
    )  # fmt: skip
    assert services.prize_rows(500_000)[0]["dc"] == 300_000  # DC never scales with naira
    assert services.prize_rows(500_000)[0]["cash"] == 175_000


def _everyone_eligible(lg):
    for n in NAMES:
        full_posts(lg["teams"][n])
    night(lg, START + dt.timedelta(days=1), NAMES, matches=6, number=1)


def test_seeding_the_tournament_and_three_stages(lg, road):
    _everyone_eligible(lg)
    rebuild_season(lg["season"])
    t = services.create_tournament_for(
        "TDL Monthly February", dt.date(2027, 2, 1), 1_000_000, "M1M", road
    )
    road.refresh_from_db()
    stages = entries.stages_of(t)
    assert [s.name for s in stages] == ["Open qualifier", "Semi-finals", "Grand final"]
    assert entries.entry_stage(t) == stages[1]
    assert t.prizes[0]["cash"] == 350_000 and t.invite_count == 0
    seeds = services.seed(road)
    assert [x.name for x in seeds] == NAMES[:12]
    semis = Entry.objects.filter(tournament=t, stage=stages[1], status="IN")
    assert semis.count() == 12 and all(e.via == "INVITED" for e in semis)
    assert entries.current_stage(t) == stages[0]
    # The frozen seeds stay even if the table changes later.
    rows = services.table(road)
    assert sum(r["seed"] for r in rows) == 12
    assert services.best_content(rows)["team"]["name"] == "T01"


def test_groups_and_advancing_qualifier_to_semis_to_final(lg, road):
    _everyone_eligible(lg)
    t = services.create_tournament_for(
        "TDL Monthly February", dt.date(2027, 2, 1), 1_000_000, "M1M", road
    )
    services.seed(road)
    q, semis, final = entries.stages_of(t)
    # Four teams (T13-T16) get into the qualifier from staff; two groups of 2, top 1 each... we
    # use advance counts of 1 for the qualifier to keep it small.
    t.advance_counts = {str(q.pk): 1, str(semis.pk): 6}
    t.save()
    for n in NAMES[12:]:
        entries.staff_add(t, lg["teams"][n], q, None)
    groups = entries.make_groups(t, q, 2, [lg["teams"][n].pk for n in NAMES[12:]])
    assert [sorted(x.name for x in g.teams.all()) for g in groups] == [
        ["T13", "T16"],
        ["T14", "T15"],
    ]
    day = MatchDay.objects.create(stage=q, number=1, date=dt.date(2027, 2, 1), title="Q")
    match = Match.objects.create(match_day=day, number=1, status=Match.Status.PUBLISHED)
    for place, n in enumerate(["T16", "T15", "T14", "T13"], start=1):
        TeamMatchResult.objects.create(
            match=match, team=lg["teams"][n], in_game_name=n, placement=place, kills=0,
            placement_points=17 - place, kill_points=0, total_points=17 - place,
        )  # fmt: skip
    rebuild_season(t.season)
    top = entries.stage_top(t, q)
    through = sorted(r["team"]["name"] for r in top if r["through"])
    assert through == ["T15", "T16"]  # the best of each group
    entries.advance(t, None, stage=q)
    assert entries.current_stage(t) == semis
    assert Entry.objects.filter(tournament=t, stage=semis, status="IN").count() == 14
    groups = entries.make_groups(t, semis, 2)
    assert sorted(g.teams.count() for g in groups) == [7, 7]
    with pytest.raises(Exception, match="last stage"):
        entries.advance(t, None, team_ids=[lg["teams"]["T01"].pk], stage=final)


def test_api(lg, road):
    _everyone_eligible(lg)
    r = APIClient().get("/api/v1/monthly")
    assert r.status_code == 200 and r.data["road"]["slug"] == road.slug
    assert len(r.data["road"]["table"]) == 16
    staff = User.objects.create_user(email="s@x.com", password="a-Long-password-42")
    StaffProfile.objects.create(user=staff)
    c = APIClient()
    c.force_authenticate(staff)
    r = c.post(
        "/api/v1/admin/monthly/tournament",
        {"name": "TDL Monthly Feb", "starts_on": "2027-02-01", "pool": 1000000, "road": road.slug},
        format="json",
    )
    assert r.status_code == 201, r.data
    r = c.patch(f"/api/v1/admin/monthly/roads/{road.slug}", {"results_weight": 50}, format="json")
    assert r.status_code == 400  # weights must add to 100
    r = c.post(f"/api/v1/admin/monthly/roads/{road.slug}/seed")
    assert r.status_code == 200 and r.data["seeded_at"]
    r = c.post(
        "/api/v1/admin/monthly/roads",
        {"name": "Road to March", "starts_on": "2027-02-01", "pool_naira": 1000000},
        format="json",
    )
    assert r.status_code == 201 and r.data["pool"] == 1000000
    assert APIClient().post("/api/v1/admin/monthly/roads", {}).status_code in (401, 403)


def _night(t, stage, number, order, lg):
    day = MatchDay.objects.create(stage=stage, number=number, date=dt.date(2027, 2, number))
    match = Match.objects.create(match_day=day, number=1, status=Match.Status.PUBLISHED)
    for place, n in enumerate(order, start=1):
        TeamMatchResult.objects.create(
            match=match, team=lg["teams"][n], in_game_name=n, placement=place, kills=0,
            placement_points=17 - place, kill_points=0, total_points=17 - place,
        )  # fmt: skip


def test_dc_reaches_teams_outside_the_final(lg, road):
    from apps.tournaments import services as tournaments

    t = services.create_tournament_for(
        "TDL Monthly February", dt.date(2027, 2, 1), 1_000_000, "M1M", road
    )
    assert t.entry_fee == 0  # registration is free
    q, semis, final = entries.stages_of(t)
    qual = NAMES[4:16]  # 12 teams, two groups of 6
    for n in qual:
        entries.staff_add(t, lg["teams"][n], q, None)
    entries.make_groups(t, q, 2, [lg["teams"][n].pk for n in qual])
    _night(t, q, 1, qual, lg)
    _night(t, semis, 2, NAMES[:8], lg)
    _night(t, final, 3, NAMES[:4], lg)
    rebuild_season(t.season)

    def names(key):
        return sorted(x["name"] for x in tournaments.team_prize_winners(t, key))

    assert names("qual_played") == sorted(qual)
    assert names("semi_out") == ["T05", "T06", "T07", "T08"]
    in_groups = entries.stage_top(t, q)
    assert names("qual:4-6") == sorted(
        r["team"]["name"] for r in in_groups if 4 <= r["group_rank"] <= 6
    )
    assert len(names("qual:4-6")) == 6
    view = tournaments.preview(t)
    rows = {p["key"]: p for p in view["prizes"]}
    assert len(rows["semi_out"]["winners"]) == 4
    assert tournaments.clean_prizes(t.prizes) == t.prizes


def test_champion_rush_final(lg, road):
    from apps.tournaments import services as tournaments

    t = services.create_tournament_for(
        "TDL Monthly February", dt.date(2027, 2, 1), 1_000_000, "M1M", road
    )
    assert t.champion_rush and t.rush_target is None
    final = entries.stages_of(t)[-1]
    order = ["T01", "T02", "T03", "T04"]
    _night(t, final, 10, order, lg)  # T01 16, T02 15
    _night(t, final, 11, order, lg)  # T01 32, T02 30
    flip = ["T02", "T01", "T03", "T04"]
    _night(t, final, 12, flip, lg)  # T02 wins on 30 (< 45): no champion. T02 46, T01 47
    rebuild_season(t.season)
    view = tournaments.preview(t)
    assert view["rush"]["champion"] is None and not view["ready"]  # target not revealed yet
    t.rush_target = 45
    t.save()
    r = tournaments.rush(t)
    assert r["champion"] is None
    assert [x["name"] for x in r["match_point"]] == ["T01", "T02"]
    _night(t, final, 13, flip, lg)  # T02 had 46 >= 45 and wins: champion
    rebuild_season(t.season)
    view = tournaments.preview(t)
    assert view["ready"] and view["rush"]["champion"]["name"] == "T02"
    assert view["rush"]["won_in_match"] == 4
    places = {p["key"]: p["winners"] for p in view["prizes"]}
    assert places["place:1"][0]["team"]["name"] == "T02"  # fewer points than T01, still champion
    assert places["place:2"][0]["team"]["name"] == "T01"


def test_staff_reveal_the_rush_target(lg, road):
    t = services.create_tournament_for(
        "TDL Monthly February", dt.date(2027, 2, 1), 1_000_000, "M1M", road
    )
    staff = User.objects.create_user(email="s@x.com", password="a-Long-password-42")
    StaffProfile.objects.create(user=staff)
    c = APIClient()
    c.force_authenticate(staff)
    r = c.patch(f"/api/v1/admin/tournaments/{t.slug}", {"rush_target": 80}, format="json")
    assert r.status_code == 200, r.data
    r = APIClient().get(f"/api/v1/tournaments/{t.slug}")
    assert r.data["champion_rush"]["target"] == 80


def test_pool_capped_at_1m_for_the_first_3_months(lg):
    from apps.socials.models import SocialConnection

    feb = services.create_road("Road to February", dt.date(2027, 1, 4))
    apr = services.create_road("Road to April", dt.date(2027, 3, 1))
    assert feb.pool_cap == 1_000_000 and apr.pool_cap is None
    # 30 teams with huge TikTok reach: each pot fills to its cap.
    for i, n in enumerate(NAMES):
        h = SocialHandle.objects.create(
            platform="TT", handle=f"{n.lower()}.tt", team=lg["teams"][n]
        )
        SocialConnection.objects.create(handle=h, external_id=str(i), access_token="t")
        p = SocialPost.objects.create(
            handle=h, platform="TT", post_id=f"v{i}", url="https://x.com/v", week=feb.starts_on,
            status="APPROVED",
        )  # fmt: skip
        p.snapshots.create(taken_at=dt.datetime(2027, 1, 5, tzinfo=dt.UTC), views=10_000_000)
    pots = services.pool(feb)
    assert pots["tiktok"]["cap"] == 500_000 and pots["tiktok"]["naira"] <= 500_000
    assert pots["naira"] <= 1_000_000
