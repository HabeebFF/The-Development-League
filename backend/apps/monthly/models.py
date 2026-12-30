"""The monthly tournament's Road: four weeks of scrims and posts that pick next month's seeds.

A Road scores every approved team out of 100: TDL results (average scrim points per match),
team-account posts and its best players' posts. Its top teams go straight into the next
monthly tournament's semi-finals; everyone else can register for the open qualifier.
"""

from __future__ import annotations

from decimal import Decimal

from django.db import models

from common.models import TimeStampedModel


class Road(TimeStampedModel):
    name = models.CharField(max_length=80, help_text='e.g. "Road to February 2027"')
    slug = models.SlugField(max_length=90, unique=True)
    starts_on = models.DateField(help_text="A Monday (Lagos time)")
    weeks = models.PositiveSmallIntegerField(default=4)
    results_weight = models.PositiveSmallIntegerField(default=60)
    team_posts_weight = models.PositiveSmallIntegerField(default=25)
    player_posts_weight = models.PositiveSmallIntegerField(default=15)
    best_players = models.PositiveSmallIntegerField(
        default=4, help_text="Players whose posts count for the team (its best posters)"
    )
    min_matches = models.PositiveSmallIntegerField(default=6)
    seeds = models.PositiveSmallIntegerField(
        default=12, help_text="Top teams that go straight into the semi-finals"
    )
    missed_weeks_allowed = models.PositiveSmallIntegerField(default=1)
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="roads",
        help_text="The tournament this Road seeds",
    )
    pool_naira = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="A fixed prize pool for the next tournament (empty: built from reach)",
    )
    # The posting window (Lagos dates). Only posts published from posts_from to posts_until
    # count, and their numbers stop counting after counts_until. Blank = the Road's own dates
    # (and 7 days after its last day for the numbers).
    posts_from = models.DateField(null=True, blank=True)
    posts_until = models.DateField(null=True, blank=True)
    counts_until = models.DateField(null=True, blank=True)
    seeded_at = models.DateTimeField(null=True, blank=True)
    pool_cap = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Most the reach pool can reach (naira, both platforms); blank = 2 x the "
        "platform cap in Socials settings",
    )
    seeded_teams = models.JSONField(default=list, blank=True, help_text="Team ids, frozen")
    content_cash_paid = models.BooleanField(default=False)

    class Meta:
        ordering = ["-starts_on"]

    def __str__(self) -> str:
        return self.name


class PredictionPrize(TimeStampedModel):
    """The month's ₦100k for the best prediction accuracy (paid on top of the tournament pool,
    outside the site). DC is never bought or turned into naira: this is a free skill contest."""

    month = models.DateField(unique=True, help_text="The 1st of the month")
    amount = models.PositiveIntegerField(default=100_000, help_text="Naira")
    min_picks = models.PositiveSmallIntegerField(default=30)
    min_nights = models.PositiveSmallIntegerField(default=8)
    min_odds = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("1.50"))
    winner = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True, help_text="e.g. bank name checked")

    class Meta:
        ordering = ["-month"]

    def __str__(self) -> str:
        return f"Prediction prize {self.month:%B %Y}"
