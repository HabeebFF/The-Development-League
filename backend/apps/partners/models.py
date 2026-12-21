"""Partner API keys: other organisations (e.g. AFC) read TDL data with a private key.

Only a hash of each key is stored, so a lost key is replaced (rotated), never shown again.
"""

from __future__ import annotations

import hashlib
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

KEY_PREFIX = "tdl_live_"


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_raw_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


class PartnerKey(models.Model):
    class Level(models.TextChoices):
        RESULTS = "RESULTS", "Results"
        FULL = "FULL", "Full"

    name = models.CharField(max_length=80, help_text='The organisation, e.g. "AFC"')
    contact_email = models.EmailField(blank=True)
    level = models.CharField(max_length=8, choices=Level.choices, default=Level.RESULTS)
    tournaments = models.ManyToManyField(
        "tournaments.Tournament",
        blank=True,
        related_name="+",
        help_text="Only these tournaments' data (no scrims); empty = everything",
    )
    key_hash = models.CharField(max_length=64, unique=True)
    key_hint = models.CharField(max_length=24, help_text="The key's first characters")
    active = models.BooleanField(default=True, help_text="Off = paused")
    expires_on = models.DateField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    rotated_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["revoked_at", "name", "pk"]

    def __str__(self) -> str:
        return f"{self.name} ({self.level})"

    def set_key(self) -> str:
        """Give this partner a new key; returns it (the only time it can be seen)."""
        raw = new_raw_key()
        self.key_hash = hash_key(raw)
        self.key_hint = raw[: len(KEY_PREFIX) + 4]
        return raw

    @property
    def is_full(self) -> bool:
        return self.level == self.Level.FULL

    def state(self, today=None) -> str:
        today = today or timezone.localdate()
        if self.revoked_at:
            return "revoked"
        if self.expires_on and today > self.expires_on:
            return "expired"
        return "active" if self.active else "paused"


class PartnerCall(models.Model):
    """One request a partner made (kept 30 days, for the usage panel)."""

    key = models.ForeignKey(PartnerKey, on_delete=models.CASCADE, related_name="calls")
    path = models.CharField(max_length=300)
    status = models.PositiveSmallIntegerField()
    cost = models.PositiveSmallIntegerField(default=1)
    at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-at"]
        indexes = [models.Index(fields=["key", "at"])]
