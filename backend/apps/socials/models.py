"""Social accounts and the TDL posts that count towards the monthly tournament.

Teams and players register their Instagram and TikTok handles, then add a link for each post
that uses #thedevelopmentleague and tags TDL. TikTok links are checked by the site (TikTok's
public embed lookup gives the caption and the author); Instagram links are checked by staff.
"""

from __future__ import annotations

from decimal import Decimal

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
    # Reach: points per view/like/comment/share-or-save (Habeeb, 2026-12-20), and each
    # platform's pot: naira = points / points_per_naira, up to the cap.
    view_points = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.5"))
    like_points = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("5"))
    comment_points = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("10"))
    share_points = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("10"))
    ig_points_per_naira = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("3"))
    tt_points_per_naira = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("3"))
    pot_cap = models.PositiveIntegerField(default=750_000, help_text="Naira, each platform")
    fallback_naira_per_post = models.PositiveIntegerField(
        default=1000, help_text="Used for a platform with no connected accounts"
    )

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
    external_id = models.CharField(
        max_length=40, blank=True, help_text="The platform's media id (connected accounts)"
    )

    class Flag(models.TextChoices):
        NONE = "", "Not flagged"
        FLAGGED = "FLAGGED", "Flagged: counts at the account's normal until checked"
        CLEARED = "CLEARED", "Checked: real"
        FAKE = "FAKE", "Confirmed fake: counts 0"

    flag = models.CharField(max_length=8, choices=Flag.choices, blank=True)
    flag_reason = models.CharField(max_length=300, blank=True)
    flagged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-week", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["platform", "post_id"], name="one_entry_per_post")
        ]

    def __str__(self) -> str:
        return f"{self.handle}: {self.post_id} ({self.status})"


class SocialConnection(TimeStampedModel):
    """A handle connected with the platform's sign-in, so the site can read its posts and
    their numbers once a day. Tokens never leave the server."""

    handle = models.OneToOneField(SocialHandle, on_delete=models.CASCADE, related_name="connection")
    external_id = models.CharField(max_length=80, help_text="Instagram user id / TikTok open_id")
    access_token = models.TextField()
    refresh_token = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    refresh_expires_at = models.DateTimeField(null=True, blank=True)
    connected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True)
    audience = models.JSONField(
        default=dict, blank=True, help_text="Follower countries, when the platform shares them"
    )

    def __str__(self) -> str:
        return f"{self.handle} (connected)"


class PostSnapshot(models.Model):
    """A post's numbers on one day (kept for the jump checks and the staff graph)."""

    post = models.ForeignKey(SocialPost, on_delete=models.CASCADE, related_name="snapshots")
    taken_at = models.DateTimeField()
    views = models.PositiveIntegerField(default=0)
    likes = models.PositiveIntegerField(default=0)
    comments = models.PositiveIntegerField(default=0)
    good_comments = models.PositiveIntegerField(
        default=0, help_text="Comments that count (Instagram: checked one by one)"
    )
    shares = models.PositiveIntegerField(default=0, help_text="Shares + saves")
    comment_times = models.JSONField(
        default=list, blank=True, help_text="When the comments came (Instagram), for bursts"
    )

    class Meta:
        ordering = ["post", "taken_at"]

    def __str__(self) -> str:
        return f"{self.post_id} @ {self.taken_at:%Y-%m-%d}"


class PostReport(models.Model):
    """Someone reports a post's numbers as bought. Staff decide; nothing happens by itself."""

    post = models.ForeignKey(SocialPost, on_delete=models.CASCADE, related_name="reports")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["post", "user"], name="one_report_per_user_post")
        ]
