"""The ₦100k prediction prize: counted picks, the race, fans only, ties and confirming."""

import datetime as dt
import uuid
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Membership, StaffProfile, User
from apps.league.models import Player, ScoringRule, Season, Team
from apps.monthly import prize as pz
from apps.predictions.models import Bet, Leg, Market, Multiple, Outcome

pytestmark = pytest.mark.django_db
LAGOS = ZoneInfo("Africa/Lagos")
JAN = dt.date(2027, 1, 1)


@pytest.fixture
def world():
    rule = ScoringRule.objects.create(name="R", placement_points={"1": 12})
    season = Season.objects.create(name="L", slug="l", scoring_rule=rule, is_active=True)
    staff = User.objects.create_user(email="s@x.com", password="a-Long-password-42")
    StaffProfile.objects.create(user=staff)
    return {"season": season, "staff": staff, "n": 0}


def market(world, night: dt.date, odds="2.00"):
    world["n"] += 1
    at = dt.datetime.combine(night, dt.time(20), tzinfo=LAGOS)
    m = Market.objects.create(
        title=f"M{world['n']}", category=Market.Category.BOOYAH, season=world["season"],
        status=Market.Status.SETTLED, opens_at=at - dt.timedelta(hours=10), closes_at=at,
        created_by=world["staff"], updated_by=world["staff"],
    )  # fmt: skip
    a = Outcome.objects.create(market=m, code="yes", label="Yes", odds=Decimal(odds))
    b = Outcome.objects.create(market=m, code="no", label="No", odds=Decimal(odds))
    return m, a, b


def bet(user, m, outcome, won: bool, odds="2.00", settled: dt.date | None = None, placed=None):
    settled_at = dt.datetime.combine(
        settled or m.closes_at.astimezone(LAGOS).date(), dt.time(23), tzinfo=LAGOS
    )
    b = Bet.objects.create(
        user=user, market=m, outcome=outcome, stake=10, odds_accepted=Decimal(odds),
        potential_return=20, status=Bet.Status.WON if won else Bet.Status.LOST,
        client_key=uuid.uuid4(), settled_at=settled_at,
    )  # fmt: skip
    if placed:
        Bet.objects.filter(pk=b.pk).update(placed_at=placed)
    return b


def fan(email="f@x.com", name="Fan"):
    return User.objects.create_user(email=email, password="a-Long-password-42", display_name=name)


def season_of_picks(world, user, wins: int, losses: int, nights: int = 8, odds="2.00"):
    """``wins + losses`` picks spread over ``nights`` January nights."""
    for i in range(wins + losses):
        m, a, _ = market(world, JAN + dt.timedelta(days=i % nights + 2), odds)
        bet(user, m, a, i < wins, odds)


def test_counted_picks_floor_first_single_and_multiples(world):
    u = fan()
    m1, a1, b1 = market(world, dt.date(2027, 1, 5))
    first = bet(u, m1, a1, won=False)
    bet(u, m1, b1, won=True, placed=first.placed_at + dt.timedelta(minutes=1))  # hedge: ignored
    m2, a2, _ = market(world, dt.date(2027, 1, 6), odds="1.20")
    bet(u, m2, a2, won=True, odds="1.20")  # under 1.50: ignored
    m3, a3, _ = market(world, dt.date(2027, 1, 7))
    bet(u, m3, a3, won=True, settled=dt.date(2027, 2, 1))  # February: ignored for January
    multi = Multiple.objects.create(
        user=u, stake=10, odds=Decimal("3.00"), potential_return=30, status=Bet.Status.WON,
        client_key=uuid.uuid4(), settled_at=dt.datetime(2027, 1, 8, 22, tzinfo=LAGOS),
    )  # fmt: skip
    m4, a4, _ = market(world, dt.date(2027, 1, 8))
    Leg.objects.create(multiple=multi, market=m4, outcome=a4, odds_accepted=Decimal("1.5"),
                       odds_counted=Decimal("1.5"), status=Bet.Status.WON)  # fmt: skip
    got = pz.picks(JAN, Decimal("1.50"))[u.pk]
    assert sorted(p["won"] for p in got) == [False, True]  # the lost first single + the multiple


def test_race_needs_picks_and_nights_and_ranks_by_accuracy(world):
    a, b, c, d = fan("a@x.com", "A"), fan("b@x.com", "B"), fan("c@x.com", "C"), fan("d@x.com", "D")
    season_of_picks(world, a, 24, 6)  # 80% of 30
    season_of_picks(world, b, 32, 8)  # 80% of 40: wins the tie on more picks
    season_of_picks(world, c, 20, 0)  # 100% but only 20 picks
    season_of_picks(world, d, 30, 0, nights=3)  # 100% but 3 nights
    data = pz.race(JAN)
    assert [r["name"] for r in data["racing"]] == ["B", "A"]
    off = {r["name"]: r for r in data["rows"] if not r["in_race"]}
    assert set(off) == {"C", "D"} and off["D"]["nights"] == 3


def test_players_team_members_and_staff_cant_win(world):
    p_user, m_user = fan("p@x.com", "P"), fan("m@x.com", "M")
    team = Team.objects.create(name="T", slug="t")
    Player.objects.create(game_uid=9, current_name_raw="P", display_name="P", search_name="p",
                          current_team=team, user=p_user)  # fmt: skip
    Membership.objects.create(user=m_user, team=team, role=Membership.Role.MANAGER)
    for u in (p_user, m_user, world["staff"]):
        season_of_picks(world, u, 30, 0)
    data = pz.race(JAN)
    assert data["racing"] == [] and all(not r["fan"] for r in data["rows"])


def test_confirm_after_the_month_and_pay(world, monkeypatch):
    a = fan("a@x.com", "A")
    season_of_picks(world, a, 25, 5)
    with pytest.raises(pz.PrizeError, match="isn't over"):
        monkeypatch.setattr(timezone, "now", lambda: dt.datetime(2027, 1, 20, tzinfo=dt.UTC))
        pz.confirm(JAN, world["staff"])
    monkeypatch.setattr(timezone, "now", lambda: dt.datetime(2027, 2, 2, tzinfo=dt.UTC))
    with pytest.raises(pz.PrizeError, match="Confirm the winner"):
        pz.mark_paid(pz.prize_for(JAN))
    prize = pz.confirm(JAN, world["staff"], note="bank name matches")
    assert prize.winner == a and prize.amount == 100_000
    pz.mark_paid(prize)
    with pytest.raises(pz.PrizeError, match="already paid"):
        pz.confirm(JAN, world["staff"])


def test_api(world):
    a = fan("a@x.com", "A")
    season_of_picks(world, a, 25, 5)
    r = APIClient().get("/api/v1/monthly/prediction-prize?month=2027-01")
    assert r.status_code == 200 and r.data["racing"][0]["name"] == "A"
    assert "user_id" not in r.data["racing"][0] and r.data["me"] is None
    c = APIClient()
    c.force_authenticate(a)
    r = c.get("/api/v1/monthly/prediction-prize?month=2027-01")
    assert r.data["me"]["picks"] == 30 and r.data["me"]["fan"]
    s = APIClient()
    s.force_authenticate(world["staff"])
    r = s.get("/api/v1/admin/monthly/prediction-prize?month=2027-01")
    assert r.data["racing"][0]["user_id"] == a.pk
    assert c.get("/api/v1/admin/monthly/prediction-prize").status_code == 403
