"""Partner API endpoints (read only). See /mnt/project-files/design/PARTNER-API.md.

Results level: seasons, tournaments, scrims, match days, matches, flat result tables,
standings, teams, players, leaders, awards. Full level adds each match's kill feed, zones,
rotations and movement tracks. Never: emails, accounts, DC, bets, staff notes, contacts.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict

from django.conf import settings
from django.db.models import Count, F, Max, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.reverse import reverse

from apps.league.models import Group, Match, MatchDay, Player, PlayerAlias, Season, Stage, Team
from apps.league.serializers import (
    MatchDaySerializer,
    MatchDetailSerializer,
    StandingRowSerializer,
    TeamRefSerializer,
)
from apps.results.models import (
    MatchEvent,
    PlayerMatchRating,
    PlayerMatchResult,
    StandingRow,
    TeamMatchResult,
    ZonePhase,
)
from apps.scrims.models import Registration, ScrimSession
from apps.tournaments.models import Tournament

from .base import PartnerView, date_param, paginate, since_param

PUB = Match.Status.PUBLISHED


def _abs(request, f) -> str | None:
    return request.build_absolute_uri(f.url) if f else None


def _team_ref(request, team: Team | None) -> dict | None:
    return TeamRefSerializer(team, context={"request": request}).data if team else None


def _player_ref(player: Player | None) -> dict | None:
    if player is None:
        return None
    return {"game_uid": str(player.game_uid), "name": player.display_name}


def _season_of_tournament(request, slug: str) -> int:
    t = Tournament.objects.filter(slug=slug).first()
    if t is None:
        raise ValidationError({"tournament": f"No tournament '{slug}'."})
    return t.season_id


# -- matches and their filters ------------------------------------------------------------------


def matches_qs(view: PartnerView, request):
    """Published matches the key may see, filtered by the query string."""
    p = request.query_params
    qs = Match.objects.filter(status=PUB).select_related(
        "map", "match_day__stage__season", "match_day__group"
    )
    scope = view.scope(request)
    if scope is not None:
        qs = qs.filter(match_day__stage__season_id__in=scope)
    if p.get("season"):
        qs = qs.filter(match_day__stage__season__slug=p["season"])
    if p.get("tournament"):
        qs = qs.filter(match_day__stage__season_id=_season_of_tournament(request, p["tournament"]))
    if p.get("match_day"):
        try:
            qs = qs.filter(match_day_id=int(p["match_day"]))
        except ValueError as exc:
            raise ValidationError({"match_day": "A match day id."}) from exc
    if p.get("map"):
        qs = qs.filter(map__slug=p["map"])
    if p.get("team"):
        qs = qs.filter(team_results__team__slug=p["team"])
    if p.get("player"):
        qs = qs.filter(player_results__player__game_uid=_uid(p["player"]))
    start, end = date_param(request, "from"), date_param(request, "to")
    if start:
        qs = qs.filter(match_day__date__gte=start)
    if end:
        qs = qs.filter(match_day__date__lte=end)
    since = since_param(request)
    if since:
        qs = qs.filter(
            Q(updated_at__gte=since)
            | Q(team_results__updated_at__gte=since)
            | Q(player_results__updated_at__gte=since)
        )
    return qs.distinct().order_by(
        F("match_day__date").desc(nulls_last=True), "-match_day__number", "-number", "-pk"
    )


def _uid(raw) -> int:
    try:
        return int(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError({"player": "Use the player's game UID."}) from exc


def _match_head(m: Match) -> dict:
    day = m.match_day
    return {
        "id": m.pk,
        "season": day.stage.season.slug,
        "stage": day.stage.name,
        "group": day.group.name if day.group else None,
        "match_day": day.pk,
        "day": day.title or f"Day {day.number}",
        "date": day.date,
        "number": m.number,
        "map": {"slug": m.map.slug, "name": m.map.name} if m.map else None,
        "room_name": m.room_name,
        "started_at": m.started_at,
        "duration_s": m.duration_s,
        "updated_at": m.updated_at,
    }


def scoped_match(view: PartnerView, request, pk: int) -> Match:
    qs = Match.objects.filter(status=PUB).select_related(
        "map", "match_day__stage__season", "match_day__group"
    )
    scope = view.scope(request)
    if scope is not None:
        qs = qs.filter(match_day__stage__season_id__in=scope)
    return get_object_or_404(qs, pk=pk)


# -- index ---------------------------------------------------------------------------------------

ENDPOINTS = [
    ("seasons", "Results", "Seasons, stages, groups and scoring rules"),
    ("seasons/<slug>", "Results", "One season"),
    ("tournaments", "Results", "Tournaments: dates, status, teams, prizes"),
    ("tournaments/<slug>", "Results", "One tournament with its prize winners and table"),
    ("scrims", "Results", "Scrim nights: sessions, maps, teams playing, called off"),
    ("match-days", "Results", "Match days with their matches"),
    ("matches", "Results", "Matches (summary)"),
    ("matches/<id>", "Results", "One match: every team's and player's result"),
    ("team-results", "Results", "One row per team per match (CSV friendly)"),
    ("player-results", "Results", "One row per player per match (CSV friendly)"),
    ("standings", "Results", "A standings table: season, stage, group or day"),
    ("teams", "Results", "Teams"),
    ("teams/<slug>", "Results", "One team with roster and season totals"),
    ("players", "Results", "Players (with game UIDs)"),
    ("players/<uid>", "Results", "One player with season totals"),
    ("leaders", "Results", "Top players by kills, knocks, damage or rating"),
    ("awards", "Results", "Weekly or monthly awards"),
    ("matches/<id>/events", "Full", "Kill feed: knocks, kills, deaths, weapons, positions"),
    ("matches/<id>/zones", "Full", "Every zone phase"),
    ("matches/<id>/rotations", "Full", "Drops, rotation paths and end spots of every team"),
    ("matches/<id>/tracks", "Full", "Every player's movement (~2 per second); costs 20 calls"),
]


class IndexView(PartnerView):
    cached = False

    def payload(self, request):
        key = request.auth
        since = timezone.now() - dt.timedelta(hours=1)
        used = key.calls.filter(at__gte=since).aggregate(n=Sum("cost"))["n"] or 0
        base = request.build_absolute_uri(reverse("partner-index"))
        return {
            "partner": key.name,
            "level": key.level,
            "tournaments_only": list(key.tournaments.values_list("slug", flat=True)),
            "calls_per_hour": settings.PARTNER_API_CALLS_PER_HOUR,
            "used_this_hour": used,
            "expires_on": key.expires_on,
            "filters": {
                "lists": "page, page_size (max 500), from, to (YYYY-MM-DD), "
                "updated_since (ISO time), season, tournament, team, player (UID), map",
                "csv": "add format=csv to any list or table",
            },
            "endpoints": [
                {
                    "path": base + path,
                    "level": level,
                    "about": about,
                    "available": level == "Results" or key.is_full,
                }
                for path, level, about in ENDPOINTS
            ],
        }


# -- seasons and tournaments ---------------------------------------------------------------------


def _season(s: Season) -> dict:
    rule = s.scoring_rule
    tournament = getattr(s, "tournament", None)
    return {
        "slug": s.slug,
        "name": s.name,
        "starts_on": s.starts_on,
        "ends_on": s.ends_on,
        "is_active": s.is_active,
        "tournament": tournament.slug if tournament else None,
        "scoring": {
            "name": rule.name,
            "placement_points": rule.placement_points,
            "default_points": rule.default_points,
            "points_per_kill": rule.points_per_kill,
        },
        "tiebreakers": s.tiebreakers,
        "stages": [
            {
                "id": st.pk,
                "name": st.name,
                "kind": st.kind,
                "order": st.order,
                "groups": [
                    {"id": g.pk, "name": g.name, "teams": [t.slug for t in g.teams.all()]}
                    for g in st.groups.all()
                ],
            }
            for st in s.stages.all()
        ],
    }


def _seasons_qs(view, request):
    qs = Season.objects.select_related("scoring_rule", "tournament").prefetch_related(
        "stages__groups__teams"
    )
    scope = view.scope(request)
    if scope is not None:
        qs = qs.filter(pk__in=scope)
    return qs.order_by(F("starts_on").desc(nulls_last=True), "-pk")


class SeasonsView(PartnerView):
    def payload(self, request):
        return paginate(request, _seasons_qs(self, request), lambda c: [_season(s) for s in c])


class SeasonView(PartnerView):
    def payload(self, request, slug):
        return _season(get_object_or_404(_seasons_qs(self, request), slug=slug))


def _tournaments_qs(view, request):
    qs = Tournament.objects.select_related("season").order_by("-starts_on", "-pk")
    scope = view.scope(request)
    return qs.filter(season_id__in=scope) if scope is not None else qs


class TournamentsView(PartnerView):
    def payload(self, request):
        from apps.tournaments import services

        def rows(chunk):
            return [
                {
                    "slug": t.slug,
                    "name": t.name,
                    "season": t.season.slug,
                    "starts_on": t.starts_on,
                    "ends_on": t.ends_on,
                    "status": services.status(t),
                    "format": t.format_note,
                    "planned_matches": t.planned_matches,
                    "teams": t.teams.count(),
                    "total_cash": services.total_cash(t.prizes),
                    "total_dc": services.total_dc(t.prizes),
                }
                for t in chunk
            ]

        return paginate(request, _tournaments_qs(self, request), rows)


class TournamentView(PartnerView):
    def payload(self, request, slug):
        from apps.tournaments.views import tournament_data

        t = get_object_or_404(_tournaments_qs(self, request), slug=slug)
        data = tournament_data(t)
        for k in ("keyword", "id"):
            data.pop(k, None)
        rows = StandingRow.objects.filter(season=t.season, scope="season").select_related("team")
        data["standings"] = StandingRowSerializer(
            rows, many=True, context={"request": request}
        ).data
        return data


# -- scrims ----------------------------------------------------------------------------------------


class ScrimsView(PartnerView):
    """Scrim nights, newest first. Default: the last 30 days and the next 7."""

    def payload(self, request):
        from apps.scrims import maps as mp
        from apps.scrims import services as sv

        if self.scope(request) is not None:  # a tournament-only key sees no scrims
            return paginate(request, [], lambda c: c)
        today = timezone.localdate()
        start = date_param(request, "from") or today - dt.timedelta(days=30)
        end = date_param(request, "to") or today + dt.timedelta(days=7)
        qs = ScrimSession.objects.filter(date__gte=start, date__lte=end).prefetch_related(
            "registrations__team"
        )
        if request.query_params.get("team"):
            qs = qs.filter(
                registrations__team__slug=request.query_params["team"],
                registrations__status=Registration.Status.REGISTERED,
            )
        qs = qs.distinct().order_by("-date", "session")
        days = defaultdict(list)
        for d in MatchDay.objects.filter(date__gte=start, date__lte=end, matches__status=PUB):
            days[d.date].append(d)

        def rows(chunk):
            out = []
            for s in chunk:
                regs = list(s.registrations.all())
                out.append(
                    {
                        "date": s.date,
                        "session": s.session,
                        "starts_at": sv.starts_at(s.date, s.session),
                        "max_teams": s.max_teams,
                        "locked": bool(s.locked_at),
                        "called_off": bool(s.called_off_at),
                        "called_off_reason": s.called_off_reason,
                        "maps": mp.names(list(s.maps or [])),
                        "teams": [
                            _team_ref(request, r.team)
                            for r in sorted(regs, key=lambda r: r.created_at)
                            if r.status == Registration.Status.REGISTERED
                        ],
                        "waitlist": sum(r.status == Registration.Status.WAITLIST for r in regs),
                        "match_days": sorted(
                            {
                                d.pk
                                for d in days.get(s.date, [])
                                if s.session in (d.title or "").upper().replace(" ", "")
                            }
                        ),
                    }
                )
            return out

        return paginate(request, qs, rows)


# -- match days and matches ------------------------------------------------------------------------


class MatchDaysView(PartnerView):
    def payload(self, request):
        from apps.league.views import _day_matches

        p = request.query_params
        qs = MatchDay.objects.filter(matches__status=PUB).select_related("stage__season", "group")
        scope = self.scope(request)
        if scope is not None:
            qs = qs.filter(stage__season_id__in=scope)
        if p.get("season"):
            qs = qs.filter(stage__season__slug=p["season"])
        if p.get("tournament"):
            qs = qs.filter(stage__season_id=_season_of_tournament(request, p["tournament"]))
        start, end, since = (
            date_param(request, "from"),
            date_param(request, "to"),
            since_param(request),
        )
        if start:
            qs = qs.filter(date__gte=start)
        if end:
            qs = qs.filter(date__lte=end)
        if since:
            qs = qs.filter(Q(updated_at__gte=since) | Q(matches__updated_at__gte=since))
        qs = (
            qs.distinct()
            .prefetch_related(_day_matches())
            .order_by(F("date").desc(nulls_last=True), "-number", "-pk")
        )

        def rows(chunk):
            data = MatchDaySerializer(chunk, many=True, context={"request": request}).data
            for day, item in zip(chunk, data, strict=True):
                item["season"] = day.stage.season.slug
                item["matches"] = [m for m in item["matches"] if m["played"]]
            return data

        return paginate(request, qs, lambda c: rows(list(c)))


class MatchesView(PartnerView):
    def payload(self, request):
        def rows(chunk):
            out = []
            for m in chunk:
                winner = next((r for r in m.team_results.all() if r.placement == 1), None)
                out.append(
                    {
                        **_match_head(m),
                        "teams": len(m.team_results.all()),
                        "booyah": _team_ref(request, winner.team) if winner else None,
                    }
                )
            return out

        qs = matches_qs(self, request).prefetch_related("team_results__team")
        return paginate(request, qs, rows)


class MatchView(PartnerView):
    def payload(self, request, pk):
        m = scoped_match(self, request, pk)
        data = MatchDetailSerializer(m, context={"request": request}).data
        return {**_match_head(m), "results": data["results"], "game_match_id": m.game_match_id}


class TeamResultsView(PartnerView):
    def payload(self, request):
        qs = (
            TeamMatchResult.objects.filter(match__in=matches_qs(self, request))
            .select_related("team", "match__map", "match__match_day__stage__season")
            .order_by(F("match__match_day__date").desc(nulls_last=True), "-match_id", "placement")
        )

        def rows(chunk):
            return [
                {
                    "match_id": r.match_id,
                    "date": r.match.match_day.date,
                    "day": r.match.match_day.title,
                    "season": r.match.match_day.stage.season.slug,
                    "match_number": r.match.number,
                    "map": r.match.map.slug if r.match.map else None,
                    "team": r.team.slug,
                    "team_name": r.team.name,
                    "team_tag": r.team.tag,
                    "placement": r.placement,
                    "booyah": r.placement == 1,
                    "kills": r.kills,
                    "placement_points": r.placement_points,
                    "kill_points": r.kill_points,
                    "total_points": r.total_points,
                    "eliminated_at_s": r.eliminated_at_s,
                }
                for r in chunk
            ]

        return paginate(request, qs, rows)


def _player_results(view, request):
    rating = PlayerMatchRating.objects.filter(
        match=OuterRef("match"), player=OuterRef("player")
    ).values("rating")[:1]
    placement = TeamMatchResult.objects.filter(
        match=OuterRef("match"), team=OuterRef("team")
    ).values("placement")[:1]
    return (
        PlayerMatchResult.objects.filter(match__in=matches_qs(view, request))
        .select_related("player", "team", "match__map", "match__match_day__stage__season")
        .annotate(rating=Subquery(rating), placement=Subquery(placement))
    )


class PlayerResultsView(PartnerView):
    def payload(self, request):
        qs = _player_results(self, request)
        if request.query_params.get("player"):
            qs = qs.filter(player__game_uid=_uid(request.query_params["player"]))
        if request.query_params.get("team"):
            qs = qs.filter(team__slug=request.query_params["team"])
        qs = qs.order_by(F("match__match_day__date").desc(nulls_last=True), "-match_id", "-kills")

        def rows(chunk):
            return [
                {
                    "match_id": r.match_id,
                    "date": r.match.match_day.date,
                    "day": r.match.match_day.title,
                    "season": r.match.match_day.stage.season.slug,
                    "match_number": r.match.number,
                    "map": r.match.map.slug if r.match.map else None,
                    "game_uid": str(r.player.game_uid),
                    "name": r.display_name,
                    "team": r.team.slug,
                    "team_name": r.team.name,
                    "placement": r.placement,
                    "kills": r.kills,
                    "knocks": r.knocks,
                    "headshot_knocks": r.headshot_knocks,
                    "deaths": r.deaths,
                    "respawns": r.respawns,
                    "damage_dealt": r.damage_dealt,
                    "damage_taken": r.damage_taken,
                    "zone_damage": r.zone_damage,
                    "mvp": r.is_mvp,
                    "rating": r.rating,
                }
                for r in chunk
            ]

        return paginate(request, qs, rows)


# -- standings -------------------------------------------------------------------------------------


class StandingsView(PartnerView):
    """``?season=`` (or ``?tournament=``; default the active season) then optionally
    ``?match_day=``, ``?group=`` or ``?stage=``."""

    def payload(self, request):
        p = request.query_params
        seasons = Season.objects.all()
        scope = self.scope(request)
        if scope is not None:
            seasons = seasons.filter(pk__in=scope)
        if p.get("season"):
            season = seasons.filter(slug=p["season"]).first()
        elif p.get("tournament"):
            season = seasons.filter(pk=_season_of_tournament(request, p["tournament"])).first()
        else:
            season = (
                seasons.filter(is_active=True).first()
                or seasons.order_by(F("starts_on").desc(nulls_last=True)).first()
            )
        if season is None:
            raise NotFound("No such season for this key.")

        def pick(name, model, **lookup):
            raw = p.get(name)
            if not raw:
                return None
            try:
                obj = model.objects.filter(pk=int(raw), **lookup).first()
            except ValueError:
                obj = None
            if obj is None:
                raise NotFound(f"No {name} {raw} in {season.slug}.")
            return obj

        if day := pick("match_day", MatchDay, stage__season=season):
            scope_key = f"day:{day.pk}"
        elif group := pick("group", Group, stage__season=season):
            scope_key = f"group:{group.pk}"
        elif stage := pick("stage", Stage, season=season):
            scope_key = f"stage:{stage.pk}"
        else:
            scope_key = "season"
        rows = StandingRow.objects.filter(season=season, scope=scope_key).select_related("team")
        return {
            "season": season.slug,
            "scope": scope_key,
            "tiebreakers": season.tiebreakers,
            "updated_at": max((r.updated_at for r in rows), default=None),
            "rows": StandingRowSerializer(rows, many=True, context={"request": request}).data,
        }


# -- teams and players -----------------------------------------------------------------------------


def _teams_qs(view, request):
    qs = Team.objects.filter(status=Team.Status.APPROVED)
    scope = view.scope(request)
    if scope is not None:
        qs = qs.filter(
            Q(match_results__match__match_day__stage__season_id__in=scope)
            | Q(tournaments__season_id__in=scope)
        ).distinct()
    return qs


def _team(request, t: Team) -> dict:
    return {
        "id": t.pk,
        "slug": t.slug,
        "name": t.name,
        "tag": t.tag,
        "logo": _abs(request, t.logo),
        "primary_color": t.primary_color,
        "secondary_color": t.secondary_color,
        "country": t.country,
        "socials": t.socials,
        "league_member": t.is_league_member,
        "updated_at": t.updated_at,
    }


class TeamsView(PartnerView):
    def payload(self, request):
        qs = _teams_qs(self, request)
        p = request.query_params
        if p.get("search"):
            qs = qs.filter(Q(name__icontains=p["search"]) | Q(tag__icontains=p["search"]))
        if since := since_param(request):
            qs = qs.filter(updated_at__gte=since)
        return paginate(request, qs.order_by("name"), lambda c: [_team(request, t) for t in c])


class TeamView(PartnerView):
    def payload(self, request, slug):
        from apps.results.roster import roster

        t = get_object_or_404(_teams_qs(self, request), slug=slug)
        rows = StandingRow.objects.filter(team=t, scope="season").select_related("season")
        scope = self.scope(request)
        if scope is not None:
            rows = rows.filter(season_id__in=scope)
        full = roster(t)
        for item in [*full["players"], *full["former"]]:
            if item.get("photo"):
                item["photo"] = request.build_absolute_uri(item["photo"])
        return {
            **_team(request, t),
            "roster": full["players"],
            "former": full["former"],
            "seasons": [
                {
                    "season": r.season.slug,
                    "rank": r.rank,
                    "matches_played": r.matches_played,
                    "booyahs": r.booyahs,
                    "kills": r.kills,
                    "placement_points": r.placement_points,
                    "kill_points": r.kill_points,
                    "total_points": r.total_points,
                    "avg_placement": r.avg_placement,
                }
                for r in rows.order_by("-season__starts_on")
            ],
        }


def _players_qs(view, request):
    qs = Player.objects.select_related("current_team")
    scope = view.scope(request)
    if scope is not None:
        qs = qs.filter(match_results__match__match_day__stage__season_id__in=scope).distinct()
    return qs


def _player(request, p: Player) -> dict:
    return {
        "game_uid": str(p.game_uid),
        "name": p.display_name,
        "in_game_name": p.current_name_raw,
        "team": _team_ref(request, p.current_team),
        "country": p.country,
        "role": p.card_role,
        "photo": _abs(request, p.photo_cutout or p.photo),
        "updated_at": p.updated_at,
    }


class PlayersView(PartnerView):
    def payload(self, request):
        qs = _players_qs(self, request)
        p = request.query_params
        if p.get("team"):
            qs = qs.filter(current_team__slug=p["team"])
        if p.get("search"):
            qs = qs.filter(search_name__icontains=p["search"].lower())
        if since := since_param(request):
            qs = qs.filter(updated_at__gte=since)
        return paginate(
            request, qs.order_by("display_name", "pk"), lambda c: [_player(request, x) for x in c]
        )


class PlayerView(PartnerView):
    def payload(self, request, uid):
        qs = _players_qs(self, request)
        player = qs.filter(game_uid=uid).first()
        if player is None:
            alias = PlayerAlias.objects.filter(game_uid=uid).first()
            player = qs.filter(pk=alias.player_id).first() if alias else None
        if player is None:
            raise Http404
        results = PlayerMatchResult.objects.filter(player=player, match__status=PUB)
        scope = self.scope(request)
        if scope is not None:
            results = results.filter(match__match_day__stage__season_id__in=scope)
        booyahs = set(
            TeamMatchResult.objects.filter(
                placement=1, match__in=results.values("match")
            ).values_list("match_id", "team_id")
        )
        ratings = defaultdict(list)
        for season, r in PlayerMatchRating.objects.filter(
            player=player, match__in=results.values("match")
        ).values_list("match__match_day__stage__season__slug", "rating"):
            ratings[season].append(r)
        seasons: dict[str, dict] = {}
        for r in results.values(
            "match_id",
            "team_id",
            "kills",
            "knocks",
            "headshot_knocks",
            "deaths",
            "damage_dealt",
            "is_mvp",
            season=F("match__match_day__stage__season__slug"),
        ):
            s = seasons.setdefault(
                r["season"],
                {
                    "season": r["season"],
                    "matches": 0,
                    "kills": 0,
                    "knocks": 0,
                    "headshot_knocks": 0,
                    "deaths": 0,
                    "damage_dealt": 0,
                    "mvps": 0,
                    "booyahs": 0,
                },
            )
            s["matches"] += 1
            for k in ("kills", "knocks", "headshot_knocks", "deaths", "damage_dealt"):
                s[k] += r[k] or 0
            s["mvps"] += bool(r["is_mvp"])
            s["booyahs"] += (r["match_id"], r["team_id"]) in booyahs
        for slug, s in seasons.items():
            rs = ratings.get(slug)
            s["avg_rating"] = round(sum(rs) / len(rs), 2) if rs else None
        return {**_player(request, player), "seasons": list(seasons.values())}


# -- leaders and awards ----------------------------------------------------------------------------

ORDERS = {
    "kills": "-kills",
    "knocks": "-knocks",
    "damage": "-damage",
    "rating": "-avg_rating",
    "mvps": "-mvps",
}


class LeadersView(PartnerView):
    """Top players over the filtered matches. ``?order=kills|knocks|damage|rating|mvps``,
    ``?min_matches=`` (default 1), ``?limit=`` (default 50, max 200)."""

    def payload(self, request):
        p = request.query_params
        order = p.get("order", "kills")
        if order not in ORDERS:
            raise ValidationError({"order": f"One of: {', '.join(ORDERS)}."})
        try:
            limit = min(200, max(1, int(p.get("limit", 50))))
            min_matches = max(1, int(p.get("min_matches", 1)))
        except ValueError as exc:
            raise ValidationError({"limit": "Whole numbers."}) from exc
        matches = matches_qs(self, request)
        rating = (
            PlayerMatchRating.objects.filter(player=OuterRef("player"), match__in=matches)
            .values("player")
            .annotate(a=Sum("rating") / Count("id"))
            .values("a")[:1]
        )
        rows = (
            PlayerMatchResult.objects.filter(match__in=matches)
            .values("player")
            .annotate(
                matches=Count("match", distinct=True),
                kills=Coalesce(Sum("kills"), 0),
                knocks=Coalesce(Sum("knocks"), 0),
                headshot_knocks=Coalesce(Sum("headshot_knocks"), 0),
                damage=Coalesce(Sum("damage_dealt"), 0),
                mvps=Count("id", filter=Q(is_mvp=True)),
                last_team=Max("team"),
                avg_rating=Subquery(rating),
            )
            .filter(matches__gte=min_matches)
            .order_by(F(ORDERS[order][1:]).desc(nulls_last=True), "-matches")[:limit]
        )
        rows = list(rows)
        players = Player.objects.in_bulk([r["player"] for r in rows])
        teams = Team.objects.in_bulk([r["last_team"] for r in rows])
        out = []
        for rank, r in enumerate(rows, 1):
            pl = players[r["player"]]
            out.append(
                {
                    "rank": rank,
                    "game_uid": str(pl.game_uid),
                    "name": pl.display_name,
                    "team": _team_ref(request, pl.current_team or teams.get(r["last_team"])),
                    "matches": r["matches"],
                    "kills": r["kills"],
                    "knocks": r["knocks"],
                    "headshot_knocks": r["headshot_knocks"],
                    "damage": r["damage"],
                    "mvps": r["mvps"],
                    "avg_rating": round(r["avg_rating"], 2) if r["avg_rating"] else None,
                    "kills_per_match": round(r["kills"] / r["matches"], 2),
                }
            )
        return {"order": order, "rows": out}


class AwardsView(PartnerView):
    """``?period=week|month`` and ``?date=`` any day in it (default the latest)."""

    def payload(self, request):
        from apps.results.awards import awards, latest_day

        if self.scope(request) is not None:
            raise NotFound("Awards cover all TDL matches; this key is for tournaments only.")
        kind = "month" if request.query_params.get("period") == "month" else "week"
        day = date_param(request, "date") or latest_day() or timezone.localdate()
        return awards(kind, day)


# -- Full level: what happened inside a match ------------------------------------------------------


class MatchEventsView(PartnerView):
    """Kill feed: every knock, kill, death, respawn and team elimination, in time order.
    Positions are world decimetres (same as zones, rotations and tracks)."""

    full_only = True

    def payload(self, request, pk):
        from apps.results.weapons import names as weapon_names

        m = scoped_match(self, request, pk)
        weapons = weapon_names()
        events = (
            MatchEvent.objects.filter(match=m)
            .select_related("actor_player", "target_player", "actor_team", "target_team")
            .order_by(F("game_time_s").asc(nulls_last=True), "id")
        )
        kind = request.query_params.get("kind")
        if kind:
            events = events.filter(kind=kind.upper())
        return {
            **_match_head(m),
            "events": [
                {
                    "kind": e.kind,
                    "t": e.game_time_s,
                    "at": e.wall_time,
                    "actor": _player_ref(e.actor_player),
                    "actor_team": e.actor_team.slug if e.actor_team else None,
                    "target": _player_ref(e.target_player),
                    "target_team": e.target_team.slug if e.target_team else None,
                    "headshot": e.headshot,
                    "weapon_id": e.weapon_id,
                    "weapon": weapons.get(e.weapon_id) if e.weapon_id is not None else None,
                    "x": e.x,
                    "y": e.y,
                    "z": e.z,
                    "tx": e.tx,
                    "ty": e.ty,
                    "tz": e.tz,
                }
                for e in events
            ],
        }


class MatchZonesView(PartnerView):
    full_only = True

    def payload(self, request, pk):
        from apps.rotations.serializers import ZonePhaseSerializer

        m = scoped_match(self, request, pk)
        zones = ZonePhase.objects.filter(match=m).order_by("stage_index", "game_time_s")
        return {**_match_head(m), "zones": ZonePhaseSerializer(zones, many=True).data}


def _entity_uids(m: Match) -> dict[int, str]:
    return {
        e: str(uid)
        for e, uid in PlayerMatchResult.objects.filter(
            match=m, entity_id__isnull=False
        ).values_list("entity_id", "player__game_uid")
    }


class MatchRotationsView(PartnerView):
    """Each team's checkpoints (drop, rotations, end spot), its real path as ``[t, x, z]``
    segments, and each player's path, deaths and knocks."""

    full_only = True

    def payload(self, request, pk):
        from apps.rotations.views import rotations_payload

        m = scoped_match(self, request, pk)
        data = rotations_payload(m, request)
        uids = _entity_uids(m)
        for item in data["rotations"]:
            item.pop("plotted_by", None)
            for pl in item.get("players", []):
                pl["game_uid"] = uids.get(pl["entity_id"])
        return {**_match_head(m), "rotations": data["rotations"]}


class MatchTracksView(PartnerView):
    """Every player's movement (``points``: ``[x, z]`` every ``step_s`` from ``start_s``,
    ``null`` while not in the feed), zones, kills, knocks, hits and UAVs. Heavy: costs 20."""

    full_only = True
    cost = 20

    def payload(self, request, pk):
        from apps.rotations.views import replay_payload

        m = scoped_match(self, request, pk)
        data = replay_payload(m, request, set(request.query_params.getlist("team")))
        uids = _entity_uids(m)
        for pl in data["players"]:
            pl["game_uid"] = uids.get(pl["entity_id"])
        data.pop("match", None)
        data.pop("map", None)
        return {**_match_head(m), **data}
