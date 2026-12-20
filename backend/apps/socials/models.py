"""Social accounts and the TDL posts that count towards the monthly tournament.

Teams and players register their Instagram and TikTok handles, then add a link for each post
that uses #thedevelopmentleague and tags TDL. TikTok links are checked by the site (TikTok's
public embed lookup gives the caption and the author); Instagram links are checked by staff.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class Platform(models.TextChoices):
    INSTAGRAM = "IG", "Instagram"
    TIKTOK = "TT", "TikTok"


class SocialSettings(models.Model):
    """One row: what a post must contain and how many count a week."""

    hashtag = models.CharField(max_length=60, default="thedevelopmentleague")
    instagram_handle = models.CharField(
        max_length=60, blank=True, help_text="TDL's Instagram handle, without @"
    )
    tiktok_handle = models.CharField(
        max_length=60, blank=True, help_text="TDL's TikTok handle, without @"
    )
    team_posts_per_week = models.PositiveSmallIntegerField(default=3)
    player_posts_per_week = models.PositiveSmallIntegerField(default=2)

    class Meta:
        verbose_name_plural = "Social settings"

    def __str__(self) -> str:
        return "Social settings"

    @classmethod
    def get(cls) -> SocialSettings:
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def tdl_handle(self, platform: str) -> str:
        return self.instagram_handle if platform == Platform.INSTAGRAM else self.tiktok_handle


class SocialHandle(TimeStampedModel):
    """A team's or a player's account on one platform."""

    platform = models.CharField(max_length=2, choices=Platform.choices)
    handle = models.CharField(max_length=60, help_text="Lower case, without @")
    team = models.ForeignKey(
        "league.Team", on_delete=models.CASCADE, null=True, blank=True, related_name="handles"
    )
    player = models.ForeignKey(
        "league.Player", on_delete=models.CASCADE, null=True, blank=True, related_name="handles"
    )
    locked = models.BooleanField(
        default=False, help_text="Locked once a post is approved; staff can still change it"
    )

    class Meta:
        ordering = ["platform", "handle"]
        constraints = [
            models.UniqueConstraint(fields=["platform", "handle"], name="one_owner_per_handle"),
            models.UniqueConstraint(
                fields=["team", "platform"],
                condition=models.Q(team__isnull=False),
                name="one_handle_per_team_platform",
            ),
            models.UniqueConstraint(
                fields=["player", "platform"],
                condition=models.Q(player__isnull=False),
                name="one_handle_per_player_platform",
            ),
            models.CheckConstraint(
                condition=(models.Q(team__isnull=False) & models.Q(player__isnull=True))
                | (models.Q(team__isnull=True) & models.Q(player__isnull=False)),
                name="handle_has_one_owner",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_platform_display()} @{self.handle}"

    @property
    def owner_name(self) -> str:
        return self.team.name if self.team_id else self.player.display_name


class SocialPost(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Checking"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        REMOVED = "REMOVED", "Deleted from the platform"

    class CheckedBy(models.TextChoices):
        NONE = "", "Not yet"
        SITE = "SITE", "Checked by the site"
        STAFF = "STAFF", "Checked by staff"

    handle = models.ForeignKey(SocialHandle, on_delete=models.CASCADE, related_name="posts")
    platform = models.CharField(max_length=2, choices=Platform.choices)
    post_id = models.CharField(max_length=40, help_text="Instagram shortcode or TikTok video ID")
    url = models.URLField(max_length=300)
    week = models.DateField(help_text="Monday of the week it counts for (Lagos time)")
    posted_at = models.DateTimeField(null=True, blank=True)
    caption = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    checked_by = models.CharField(max_length=5, choices=CheckedBy.choices, blank=True)
    reason = models.CharField(max_length=200, blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-week", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["platform", "post_id"], name="one_entry_per_post")
        ]

    def __str__(self) -> str:
        return f"{self.handle}: {self.post_id} ({self.status})"
