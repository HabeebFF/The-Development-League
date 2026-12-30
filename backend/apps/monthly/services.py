"""The Road score, seeding the monthly tournament, and its prize split.

Score out of 100 (weights are Road settings, default 60 / 25 / 15):
- TDL results: the team's average scrim points per match over the Road's weeks, against the
  best average (teams below ``min_matches`` don't set the best). An average, not a total, since
  only about 15 teams get a scrim slot a night.
- Team posts: the team account's posts (both platforms = 1, one platform = half, up to the
  weekly number) out of the most it could make.
- Player posts: the average of the team's ``best_players`` best posters, out of the most.
Gates (a team that fails one can't be a seed): approved and not suspended, 4+ players on the
roster, ``min_matches`` scrim matches played, and the team account met its weekly posts in all
but ``missed_weeks_allowed`` weeks.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from apps.league.models import Match, Player, Team
from apps.results.models import TeamMatchResult
from apps.scrims.services import active_suspension, local_tz
from apps.socials import reach
from apps.socials import services as socials
from apps.tournaments import entries
from apps.tournaments.models import Entry, Tournament
from apps.tournaments.services import TournamentError, create_tournament

from .models import Road

# The prize table (Habeeb 2026-12-21). Cash: share of the pool, final only (₦1M -> 350k, 200k,
# 130k, 80k, 50k, 40k, MVP 60k, most kills 50k, best IGL 40k). DC: fixed, never tied to the
# pool, and it reaches teams that don't make the final. Team DC is shared by the players who
# played. Registration for the open qualifier is free.
SPLIT = [
    # key, label, cash % of pool, DC (each team / player)
    ("place:1", "1st", 35, 300_000),
    ("place:2", "2nd", 20, 200_000),
    ("place:3", "3rd", 13, 125_000),
    ("place:4", "4th", 8, 75_000),
    ("place:5", "5th", 5, 50_000),
    ("place:6", "6th", 4, 40_000),
    ("place:7-12", "7th to 12th (each)", 0, 30_000),
    ("semi_out", "Out in the semi-finals (each team)", 0, 15_000),
    ("qual:4-6", "Qualifier group 4th to 6th (each team)", 0, 5_000),
    ("qual_played", "Played the qualifier (each team)", 0, 2_000),
    ("mvp", "Tournament MVP", 6, 0),
    ("top_kills", "Most kills", 5, 0),
    ("best_igl", "Best IGL", 4, 0),
]
ENTRY_FEE = 0
# Habeeb 2026-12-21: the pool is capped at ₦1M for the league's first 3 months (Jan-Mar 2027
# tournaments; January is fixed). Roads starting before March feed Feb and Mar.
EARLY_CAP = 1_000_000
CAP_UNTIL = dt.date(2027, 3, 1)


class RoadError(Exception):
    """A rule stopped the change; the message is shown as it is."""


# -- weeks and matches ---------------------------------------------------------------------------


def road_weeks(road: Road) -> list[dt.date]:
    return [road.starts_on + dt.timedelta(days=7 * i) for i in range(road.weeks)]


def window(road: Road) -> dict:
    """The posting window: first and last day a post can be published, and the last day its
    numbers count (Lagos dates)."""
    first = road.posts_from or road.starts_on
    last = road.posts_until or road_end(road)
    return {
        "from": first,
        "until": last,
        "counts_until": road.counts_until or last + dt.timedelta(days=7),
    }


def road_end(road: Road) -> dt.date:
    """The Road's last day (a Sunday)."""
    return road.starts_on + dt.timedelta(days=7 * road.weeks - 1)


def _match_day(started_at, day_date) -> dt.date | None:
    if started_at:
        return timezone.localtime(started_at, local_tz()).date()
    return day_date


def scrim_results(road: Road) -> dict[int, dict]:
    """{team id: {"matches", "points", "kills"}} from published scrim matches in the Road."""
    start, end = road.starts_on, road_end(road)
    rows = TeamMatchResult.objects.filter(
        match__status=Match.Status.PUBLISHED,
        match__match_day__stage__season__tournament__isnull=True,
        match__match_day__date__range=(start - dt.timedelta(days=1), end + dt.timedelta(days=1)),
    ).values_list("team_id", "total_points", "kills", "match__started_at", "match__match_day__date")
    out: dict[int, dict] = defaultdict(lambda: {"matches": 0, "points": 0, "kills": 0})
    for team_id, points, kills, started_at, day_date in rows:
        day = _match_day(started_at, day_date)
        if day is None or not start <= day <= end:
            continue
        r = out[team_id]
        r["matches"] += 1
        r["points"] += points
        r["kills"] += kills
    return out


# -- the table -----------------------------------------------------------------------------------


def _posts(counts: dict, weeks: list[dt.date], per: int) -> tuple[float, int]:
    """(posts over the Road, weeks the weekly number was met)."""
    total, met = 0.0, 0
    for w in weeks:
        n = socials.week_posts(counts.get(w, {}), per)
        total += n
        met += n >= per
    return total, met


def table(road: Road) -> list[dict]:
    """Every approved team, best first: score parts, gates and whether it's a seed."""
    weeks = road_weeks(road)
    teams = list(Team.objects.filter(status=Team.Status.APPROVED).order_by("name"))
    roster: dict[int, list[int]] = defaultdict(list)
    for pid, tid in Player.objects.filter(current_team__in=teams).values_list(
        "pk", "current_team_id"
    ):
        roster[tid].append(pid)
    counts = socials.week_counts(
        weeks,
        teams=teams,
        players=[p for ids in roster.values() for p in ids],
        window=window(road),
    )
    team_per, player_per = socials.per_week("team"), socials.per_week("player")
    team_max = team_per * len(weeks)
    player_max = player_per * len(weeks)
    results = scrim_results(road)
    strikes = reach.strikes_by_team(weeks)
    averages = [
        r["points"] / r["matches"] for r in results.values() if r["matches"] >= road.min_matches
    ]
    best_avg = max(averages, default=0)

    rows = []
    for team in teams:
        r = results.get(team.pk, {"matches": 0, "points": 0, "kills": 0})
        avg = r["points"] / r["matches"] if r["matches"] else 0.0
        res_score = min(avg / best_avg, 1.0) * road.results_weight if best_avg else 0.0
        team_posts, weeks_met = _posts(counts.get(("team", team.pk), {}), weeks, team_per)
        player_posts = sorted(
            (
                _posts(counts.get(("player", pid), {}), weeks, player_per)[0]
                for pid in roster[team.pk]
            ),
            reverse=True,
        )
        best = player_posts[: road.best_players]
        player_avg = sum(best) / road.best_players if road.best_players else 0.0
        team_score = (team_posts / team_max) * road.team_posts_weight if team_max else 0.0
        player_score = (player_avg / player_max) * road.player_posts_weight if player_max else 0.0
        fakes = strikes.get(team.pk, 0)
        if fakes:  # a confirmed fake post: the team's social scores count 0 for this Road
            team_score = player_score = 0.0
        suspended = active_suspension(team) is not None
        gates = {
            "roster": len(roster[team.pk]) >= 4,
            "matches": r["matches"] >= road.min_matches,
            "posts": weeks_met >= len(weeks) - road.missed_weeks_allowed,
            "not_suspended": not suspended,
            "fair_play": fakes < 2,
        }
        rows.append(
            {
                "team": {"id": team.pk, "name": team.name, "slug": team.slug, "tag": team.tag},
                "matches": r["matches"],
                "kills": r["kills"],
                "average": round(avg, 2),
                "results": round(res_score, 1),
                "team_posts": team_posts,
                "team_score": round(team_score, 1),
                "player_posts": round(player_avg, 2),
                "player_score": round(player_score, 1),
                "all_posts": team_posts + sum(player_posts),
                "weeks_met": weeks_met,
                "fake_posts": fakes,
                "gates": gates,
                "eligible": all(gates.values()),
                "score": round(res_score + team_score + player_score, 1),
            }
        )
    rows.sort(key=lambda x: (not x["eligible"], -x["score"], -x["results"], -x["kills"]))
    rank = 0
    for row in rows:
        row["rank"] = (rank := rank + 1) if row["eligible"] else None
        row["seed"] = bool(row["eligible"] and row["rank"] <= road.seeds)
    if road.seeded_at:
        frozen = set(road.seeded_teams)
        for row in rows:
            row["seed"] = row["team"]["id"] in frozen
    return rows


def pool(road: Road) -> dict:
    """The tournament's prize pool: fixed by staff, or grown from this Road's reach
    (each platform's pot up to its cap)."""
    pots = reach.pool(road_weeks(road), road.pool_cap, window(road))
    fixed = road.pool_naira is not None
    return {"fixed": fixed, "naira": road.pool_naira if fixed else pots["total"], **pots}


def best_content(rows: list[dict]) -> dict | None:
    """The seed with the most approved posts (team account + all its players)."""
    seeds = [r for r in rows if r["seed"] and r["all_posts"] > 0]
    return max(seeds, key=lambda r: (r["all_posts"], r["score"]), default=None)


# -- prizes --------------------------------------------------------------------------------------


def prize_rows(pool: int) -> list[dict]:
    """The tournament's prize table for a pool (cash rounded down to ₦1,000)."""
    return [
        {"key": key, "label": label, "cash": pool * share // 100 // 1000 * 1000, "dc": dc}
        for key, label, share, dc in SPLIT
    ]


# -- staff ---------------------------------------------------------------------------------------


def create_road(name: str, starts_on: dt.date, **fields) -> Road:
    from django.utils.text import slugify

    if starts_on.weekday() != 0:
        raise RoadError("A Road starts on a Monday.")
    slug = slugify(name)[:80] or f"road-{starts_on}"
    if Road.objects.filter(slug=slug).exists():
        raise RoadError("There's already a Road with that name.")
    if starts_on < CAP_UNTIL:  # the league's first 3 months: pool capped at ₦1M
        fields.setdefault("pool_cap", EARLY_CAP)
    return Road.objects.create(name=name, slug=slug, starts_on=starts_on, **fields)


@transaction.atomic
def create_tournament_for(
    name: str, starts_on: dt.date, pool: int, keyword: str = "", road: Road | None = None
) -> Tournament:
    """A monthly tournament: Open qualifier > Semi-finals > Grand final, prizes from the pool.
    The 12 seeds come from a Road (or staff invite them, as in January)."""
    from apps.league.models import Stage

    if pool <= 0:
        raise RoadError("Give the prize pool in naira.")
    t = create_tournament(
        name,
        keyword=keyword,
        starts_on=starts_on,
        ends_on=starts_on + dt.timedelta(days=17),
        format_note=(
            "Mon to Thu, 7-9 PM. Open qualifier: 4 groups, 6 maps each. Semi-finals: 2 groups,"
            " 6 maps a night over 2 nights. Grand final: Champion Rush (points revealed on the day)"
        ),
        planned_matches=48,  # qualifier 4 x 6 + semis 2 x 2 x 6; the final runs to a champion
    )
    final = t.season.stages.get()
    final.name, final.order = "Grand final", 3
    final.save(update_fields=["name", "order", "updated_at"])
    q = Stage.objects.create(season=t.season, name="Open qualifier", order=1)
    semis = Stage.objects.create(season=t.season, name="Semi-finals", order=2)
    t.prizes = prize_rows(pool)
    t.entry_fee, t.places, t.invite_count = ENTRY_FEE, 48, 0
    t.champion_rush = True
    t.advance_counts = {str(q.pk): 3, str(semis.pk): 6}
    t.save()
    if road is not None:
        road.tournament = t
        road.save(update_fields=["tournament", "updated_at"])
    return t


@transaction.atomic
def seed(road: Road, actor=None) -> list[Team]:
    """Invite the Road's seeds straight into its tournament's semi-finals (free) and freeze
    them. Run once the Road is over; again to replace (say after a fix)."""
    t = road.tournament
    if t is None:
        raise RoadError("Pick the tournament this Road seeds first.")
    if len(entries.stages_of(t)) < 3:
        raise RoadError("The tournament needs a qualifier, semi-finals and a final.")
    road = Road.objects.select_for_update().get(pk=road.pk)
    road.seeded_at = None
    picks = [r for r in table(road) if r["seed"]]
    if not picks:
        raise RoadError("No team meets the gates yet.")
    teams = {x.pk: x for x in Team.objects.filter(pk__in=[r["team"]["id"] for r in picks])}
    semis = entries.entry_stage(t)
    try:
        for row in Entry.objects.select_for_update().filter(
            tournament=t, stage=semis, via=Entry.Via.INVITED, status=Entry.Status.IN
        ):
            if row.team_id not in teams:
                row.status, row.note = Entry.Status.REMOVED, "No longer a seed"
                row.save(update_fields=["status", "note", "updated_at"])
        for r in picks:
            entries._invite(t, semis, teams[r["team"]["id"]])
    except TournamentError as exc:
        raise RoadError(str(exc)) from exc
    t.invited_at = timezone.now()
    t.save(update_fields=["invited_at", "updated_at"])
    entries.sync_teams(t)
    road.seeded_at = timezone.now()
    road.seeded_teams = [r["team"]["id"] for r in picks]
    road.save(update_fields=["seeded_at", "seeded_teams", "updated_at"])
    return [teams[r["team"]["id"]] for r in picks]


def current(today: dt.date | None = None) -> Road | None:
    """The Road running now, else the latest one that started, else the next one."""
    today = today or timezone.localtime(timezone.now(), local_tz()).date()
    started = Road.objects.filter(starts_on__lte=today).order_by("-starts_on").first()
    return started or Road.objects.order_by("starts_on").first()
