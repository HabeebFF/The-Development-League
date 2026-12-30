"""The Road to the monthly tournament (public), and staff: Roads, the tournament, seeding."""

from __future__ import annotations

import datetime as dt

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.socials.models import SocialSettings
from apps.tournaments.models import Tournament
from apps.tournaments.services import TournamentError
from common.permissions import IsStaff, PublicRead

from . import services
from .models import Road
from .services import RoadError


def _err(exc: Exception):
    raise ValidationError({"detail": str(exc)}) from exc


def road_data(road: Road, *, with_table: bool = True) -> dict:
    rows = services.table(road) if with_table else []
    pots = services.pool(road)
    pool = pots["naira"]
    t = road.tournament
    content = services.best_content(rows) if rows else None
    conf = SocialSettings.get()
    return {
        "name": road.name,
        "slug": road.slug,
        "starts_on": road.starts_on,
        "ends_on": services.road_end(road),
        "weeks": [w for w in services.road_weeks(road)],
        "weights": {
            "results": road.results_weight,
            "team_posts": road.team_posts_weight,
            "player_posts": road.player_posts_weight,
        },
        "best_players": road.best_players,
        "min_matches": road.min_matches,
        "seeds": road.seeds,
        "missed_weeks_allowed": road.missed_weeks_allowed,
        "posts_per_week": {"team": conf.team_posts_per_week, "player": conf.player_posts_per_week},
        "hashtag": conf.hashtag,
        "tdl_handles": {"instagram": conf.instagram_handle, "tiktok": conf.tiktok_handle},
        "pool": pool,
        "pool_fixed": pots["fixed"],
        "pool_cap": road.pool_cap,
        "window": services.window(road),
        "pots": {"instagram": pots["instagram"], "tiktok": pots["tiktok"]},
        "prizes": services.prize_rows(pool or 0),  # DC is fixed, so show it even at ₦0
        "content_prize": None,  # no cash for best content (Habeeb 2026-12-21)
        "content_cash_paid": road.content_cash_paid,
        "best_content": content["team"] if content else None,
        "tournament": {"name": t.name, "slug": t.slug} if t else None,
        "seeded_at": road.seeded_at,
        "table": rows,
    }


class CurrentRoadView(APIView):
    """The Road running now (with its table) and the list of Roads."""

    permission_classes = [PublicRead]

    def get(self, request):
        road = services.current()
        return Response(
            {
                "road": road_data(road) if road else None,
                "roads": [
                    {"name": r.name, "slug": r.slug, "starts_on": r.starts_on}
                    for r in Road.objects.all()
                ],
            }
        )


class RoadView(APIView):
    permission_classes = [PublicRead]

    def get(self, request, slug):
        return Response(road_data(get_object_or_404(Road, slug=slug)))


# -- staff -----------------------------------------------------------------------------------------


class RoadForm(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    starts_on = serializers.DateField()
    weeks = serializers.IntegerField(min_value=1, max_value=8, required=False)
    results_weight = serializers.IntegerField(min_value=0, max_value=100, required=False)
    team_posts_weight = serializers.IntegerField(min_value=0, max_value=100, required=False)
    player_posts_weight = serializers.IntegerField(min_value=0, max_value=100, required=False)
    best_players = serializers.IntegerField(min_value=1, max_value=6, required=False)
    min_matches = serializers.IntegerField(min_value=0, max_value=100, required=False)
    seeds = serializers.IntegerField(min_value=1, max_value=48, required=False)
    missed_weeks_allowed = serializers.IntegerField(min_value=0, max_value=8, required=False)
    pool_naira = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    pool_cap = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    posts_from = serializers.DateField(required=False, allow_null=True)
    posts_until = serializers.DateField(required=False, allow_null=True)
    counts_until = serializers.DateField(required=False, allow_null=True)
    tournament = serializers.SlugField(required=False, allow_null=True, allow_blank=True)
    content_cash_paid = serializers.BooleanField(required=False)

    def validate(self, data):
        weights = [
            data.get(k) for k in ("results_weight", "team_posts_weight", "player_posts_weight")
        ]
        if all(w is not None for w in weights) and sum(weights) != 100:
            raise ValidationError("The three weights add up to 100.")
        return data


def _apply(road: Road, data: dict) -> None:
    if "tournament" in data:
        slug = data.pop("tournament")
        road.tournament = get_object_or_404(Tournament, slug=slug) if slug else None
    for key, value in data.items():
        setattr(road, key, value)
    total = road.results_weight + road.team_posts_weight + road.player_posts_weight
    if total != 100:
        raise ValidationError({"detail": "The three weights add up to 100."})
    win = services.window(road)
    if not win["from"] <= win["until"] <= win["counts_until"]:
        raise ValidationError(
            {"detail": "Check the dates: posting opens, then closes, then numbers stop."}
        )
    if road.starts_on.weekday() != 0:
        raise ValidationError({"starts_on": "A Road starts on a Monday."})
    road.save()


class StaffRoadsView(APIView):
    """POST: a new Road."""

    permission_classes = [IsStaff]

    def get(self, request):
        return Response([road_data(r, with_table=False) for r in Road.objects.all()])

    def post(self, request):
        form = RoadForm(data=request.data)
        form.is_valid(raise_exception=True)
        data = dict(form.validated_data)
        try:
            road = services.create_road(data.pop("name"), data.pop("starts_on"))
        except RoadError as exc:
            _err(exc)
        _apply(road, data)
        return Response(road_data(road), status=201)


class StaffRoadView(APIView):
    permission_classes = [IsStaff]

    def patch(self, request, slug):
        road = get_object_or_404(Road, slug=slug)
        form = RoadForm(data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        _apply(road, dict(form.validated_data))
        return Response(road_data(road))


class StaffSeedView(APIView):
    """POST: invite the Road's seeds into its tournament's semi-finals."""

    permission_classes = [IsStaff]

    def post(self, request, slug):
        road = get_object_or_404(Road, slug=slug)
        try:
            services.seed(road, request.user)
        except RoadError as exc:
            _err(exc)
        road.refresh_from_db()
        return Response(road_data(road))


class StaffNewTournamentView(APIView):
    """POST {name, starts_on, pool, keyword?, road?}: a monthly tournament (3 stages)."""

    permission_classes = [IsStaff]

    def post(self, request):
        name = str(request.data.get("name", "")).strip()
        if not name:
            raise ValidationError({"name": "Name it."})
        try:
            starts_on = dt.date.fromisoformat(str(request.data.get("starts_on")))
            pool = int(request.data.get("pool"))
        except (TypeError, ValueError):
            raise ValidationError(
                {"detail": "Give the start date and the pool in naira."}
            ) from None
        road = None
        if request.data.get("road"):
            road = get_object_or_404(Road, slug=request.data["road"])
        try:
            t = services.create_tournament_for(
                name, starts_on, pool, str(request.data.get("keyword", ""))[:40], road
            )
        except (RoadError, TournamentError) as exc:
            _err(exc)
        return Response({"name": t.name, "slug": t.slug}, status=201)


# -- the ₦100k prediction prize ------------------------------------------------------------------


def _month(value) -> dt.date:
    from apps.predictions.services import lagos_today

    if not value:
        return lagos_today().replace(day=1)
    try:
        return dt.date.fromisoformat(f"{value}-01" if len(str(value)) == 7 else str(value))
    except ValueError:
        raise ValidationError({"month": "Use YYYY-MM."}) from None


def _prize(p) -> dict:
    return {
        "month": p.month,
        "amount": p.amount,
        "min_picks": p.min_picks,
        "min_nights": p.min_nights,
        "min_odds": str(p.min_odds),
        "winner": (p.winner.display_name or "Fan") if p.winner_id else None,
        "confirmed_at": p.confirmed_at,
        "paid_at": p.paid_at,
    }


def _row(r: dict, staff: bool) -> dict:
    out = {
        "rank": r.get("rank"),
        "name": r["name"],
        "picks": r["picks"],
        "won": r["won"],
        "nights": r["nights"],
        "accuracy": r["accuracy"],
        "in_race": r["in_race"],
        "fan": r["fan"],
    }
    if staff:
        out["user_id"] = r["user_id"]
    return out


class PredictionPrizeView(APIView):
    """GET ?month=YYYY-MM: the race (top 20 in it) and where I stand."""

    permission_classes = [PublicRead]

    def get(self, request):
        from . import prize as pz

        data = pz.race(_month(request.query_params.get("month")))
        me = None
        if request.user and request.user.is_authenticated:
            mine = next((r for r in data["rows"] if r["user_id"] == request.user.pk), None)
            me = _row(mine, False) if mine else {"picks": 0, "won": 0, "nights": 0, "accuracy": 0}
            me["fan"] = request.user.pk not in pz.not_fans()
        return Response(
            {
                "prize": _prize(data["prize"]),
                "racing": [_row(r, False) for r in data["racing"][:20]],
                "me": me,
            }
        )


class StaffPredictionPrizeView(APIView):
    """GET ?month: the full race. POST {month, action: confirm|paid|unpaid, user_id?, note?}."""

    permission_classes = [IsStaff]

    def get(self, request):
        from . import prize as pz

        data = pz.race(_month(request.query_params.get("month")))
        return Response(
            {
                "prize": _prize(data["prize"]),
                "racing": [_row(r, True) for r in data["racing"]],
                "others": [_row(r, True) for r in data["rows"] if not (r["in_race"] and r["fan"])],
            }
        )

    def post(self, request):
        from . import prize as pz

        month = _month(request.data.get("month"))
        action = request.data.get("action")
        try:
            if action == "confirm":
                p = pz.confirm(
                    month,
                    request.user,
                    request.data.get("user_id"),
                    str(request.data.get("note", "")),
                )
            elif action in ("paid", "unpaid"):
                p = pz.mark_paid(pz.prize_for(month), action == "paid")
            else:
                raise ValidationError({"action": "confirm, paid or unpaid"})
        except pz.PrizeError as exc:
            _err(exc)
        return Response(_prize(p))
