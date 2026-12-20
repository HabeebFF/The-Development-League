"""The monthly ₦100k prediction prize: best accuracy, fans only.

- A pick is a settled single (WON or LOST) at odds of ``min_odds`` or more, counting only the
  first single placed on each market (backing both sides can't raise accuracy), or a settled
  multiple (one pick, won only if it won) at combined odds of ``min_odds`` or more.
- Voided picks don't count. The month is the Lagos month the pick was settled in.
- To be in the race: ``min_picks`` picks on ``min_nights`` different nights.
- Fans only: no linked game UID, no team membership, not staff.
- Accuracy = won / picks. Ties: more picks, then whoever reached their last pick first.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Membership, User
from apps.league.models import Player
from apps.predictions.models import Bet, Multiple

from .models import PredictionPrize

B = Bet.Status


class PrizeError(Exception):
    pass


def _tz() -> ZoneInfo:
    return ZoneInfo(settings.ANALYTICS_TIME_ZONE)


def month_of(day: dt.date) -> dt.date:
    return day.replace(day=1)


def prize_for(month: dt.date) -> PredictionPrize:
    obj, _ = PredictionPrize.objects.get_or_create(month=month_of(month))
    return obj


def _bounds(month: dt.date) -> tuple[dt.datetime, dt.datetime]:
    start = dt.datetime.combine(month, dt.time.min, tzinfo=_tz())
    nxt = (month + dt.timedelta(days=32)).replace(day=1)
    return start, dt.datetime.combine(nxt, dt.time.min, tzinfo=_tz())


def _night(market) -> dt.date:
    if market.fixture_id and market.fixture.date:
        return market.fixture.date
    return timezone.localtime(market.closes_at, _tz()).date()


def not_fans() -> set[int]:
    """Users who can't win: linked players, team members and staff."""
    ids = set(Player.objects.filter(user__isnull=False).values_list("user_id", flat=True))
    ids |= set(Membership.objects.filter(is_active=True).values_list("user_id", flat=True))
    ids |= {u.pk for u in User.objects.filter(staff_profile__isnull=False)}
    ids |= set(User.objects.filter(is_staff=True).values_list("pk", flat=True))
    ids |= set(User.objects.filter(is_superuser=True).values_list("pk", flat=True))
    return ids


def picks(month: dt.date, min_odds: Decimal) -> dict[int, list[dict]]:
    """{user id: [{"won", "night", "at"}]} of the month's counted picks."""
    start, end = _bounds(month)
    min_odds = Decimal(str(min_odds))
    out: dict[int, list[dict]] = defaultdict(list)
    # The first single on each market, by user (whatever it became).
    first: dict[tuple[int, int], Bet] = {}
    seen_markets = set(
        Bet.objects.filter(settled_at__gte=start, settled_at__lt=end).values_list(
            "user_id", "market_id"
        )
    )
    earliest = (
        Bet.objects.filter(
            user_id__in={u for u, _ in seen_markets}, market_id__in={m for _, m in seen_markets}
        )
        .select_related("market__fixture")
        .order_by("placed_at", "pk")
    )
    for b in earliest:
        first.setdefault((b.user_id, b.market_id), b)
    for b in first.values():
        if b.status not in (B.WON, B.LOST) or not b.settled_at:
            continue
        if not start <= b.settled_at < end or b.odds_accepted < min_odds:
            continue
        out[b.user_id].append(
            {"won": b.status == B.WON, "night": _night(b.market), "at": b.settled_at}
        )
    multiples = Multiple.objects.filter(
        status__in=[B.WON, B.LOST], settled_at__gte=start, settled_at__lt=end, odds__gte=min_odds
    ).prefetch_related("legs__market__fixture")
    for m in multiples:
        nights = [_night(leg.market) for leg in m.legs.all()]
        out[m.user_id].append(
            {"won": m.status == B.WON, "night": max(nights) if nights else None, "at": m.settled_at}
        )
    return out


def race(month: dt.date) -> dict:
    """The month's standings: those in the race (enough picks and nights) best first, and
    everyone else with how far off they are."""
    prize = prize_for(month)
    blocked = not_fans()
    rows = []
    for user_id, items in picks(prize.month, prize.min_odds).items():
        won = sum(i["won"] for i in items)
        n = len(items)
        nights = len({i["night"] for i in items if i["night"]})
        rows.append(
            {
                "user_id": user_id,
                "picks": n,
                "won": won,
                "nights": nights,
                "accuracy": round(won / n, 4) if n else 0.0,
                "last_at": max(i["at"] for i in items),
                "fan": user_id not in blocked,
                "in_race": n >= prize.min_picks and nights >= prize.min_nights,
            }
        )
    names = dict(
        User.objects.filter(pk__in=[r["user_id"] for r in rows]).values_list("pk", "display_name")
    )
    for r in rows:
        r["name"] = names.get(r["user_id"]) or "Fan"
    rows.sort(key=lambda r: (-r["accuracy"], -r["picks"], r["last_at"]))
    racing = [r for r in rows if r["in_race"] and r["fan"]]
    for i, r in enumerate(racing, start=1):
        r["rank"] = i
    return {"prize": prize, "racing": racing, "rows": rows}


@transaction.atomic
def confirm(month: dt.date, actor, user_id: int | None = None, note: str = "") -> PredictionPrize:
    """Staff confirm the winner once the month is over (the leader unless they pick someone
    else in the race, say after a failed check)."""
    prize = PredictionPrize.objects.select_for_update().get(pk=prize_for(month).pk)
    if prize.paid_at:
        raise PrizeError("This prize was already paid.")
    _, end = _bounds(prize.month)
    if timezone.now() < end:
        raise PrizeError("The month isn't over yet.")
    racing = race(prize.month)["racing"]
    if not racing:
        raise PrizeError("Nobody made the minimum picks this month.")
    pick = next((r for r in racing if r["user_id"] == user_id), None) if user_id else racing[0]
    if pick is None:
        raise PrizeError("That fan isn't in the race.")
    prize.winner_id, prize.confirmed_at, prize.confirmed_by = pick["user_id"], timezone.now(), actor
    prize.note = note[:200]
    prize.save()
    return prize


def mark_paid(prize: PredictionPrize, paid: bool = True) -> PredictionPrize:
    if paid and not prize.winner_id:
        raise PrizeError("Confirm the winner first.")
    prize.paid_at = timezone.now() if paid else None
    prize.save(update_fields=["paid_at", "updated_at"])
    return prize
