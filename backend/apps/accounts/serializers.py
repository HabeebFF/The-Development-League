from django.conf import settings
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
from rest_framework import serializers

from apps.league.models import Player, Team

from .models import Invite, Membership, PlayerClaim, StaffProfile, User


class TeamRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = ["id", "name", "tag", "slug", "status"]


class MembershipSerializer(serializers.ModelSerializer):
    team = TeamRefSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "team", "role", "is_active", "created_at"]


class MeSerializer(serializers.ModelSerializer):
    is_super_admin = serializers.BooleanField(read_only=True)
    staff_role = serializers.SerializerMethodField()
    memberships = serializers.SerializerMethodField()
    features = serializers.SerializerMethodField()
    player = serializers.SerializerMethodField()
    pending_uid_claim = serializers.SerializerMethodField()
    can_watch_replays = serializers.SerializerMethodField()
    scrim_team_ids = serializers.SerializerMethodField()
    display_name_next_change = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "display_name",
            "display_name_next_change",
            "preferred_language",
            "is_super_admin",
            "staff_role",
            "memberships",
            "features",
            "player",
            "pending_uid_claim",
            "can_watch_replays",
            "scrim_team_ids",
        ]
        read_only_fields = ["id", "email"]

    def get_staff_role(self, user: User) -> str | None:
        if user.is_superuser:
            return "SUPER_ADMIN"
        profile = StaffProfile.objects.filter(user=user).first()
        if profile:
            return profile.role
        return "STAFF" if user.is_staff else None

    def get_memberships(self, user: User):
        return MembershipSerializer(user.active_memberships(), many=True).data

    def get_features(self, user: User) -> list[str]:
        return sorted(user.features())

    def get_player(self, user: User):
        player = Player.objects.filter(user=user).first()
        if not player:
            return None
        # The approved card photo doubles as the account's profile picture.
        photo = player.photo or player.photo_cutout
        return {
            "game_uid": str(player.game_uid),
            "display_name": player.display_name,
            "photo": photo.url if photo else None,
        }

    def get_can_watch_replays(self, user: User) -> bool:
        return user.can_watch_replays()

    def get_scrim_team_ids(self, user: User) -> list[int] | None:
        """Teams whose matches they can watch again; null means every match."""
        teams = user.scrim_team_ids()
        return None if teams is None else sorted(teams)

    def get_pending_uid_claim(self, user: User) -> str | None:
        claim = user.player_claims.filter(status=PlayerClaim.Status.PENDING).first()
        return str(claim.game_uid) if claim else None

    def get_display_name_next_change(self, user: User) -> str | None:
        """When they can rename again, if they're still waiting."""
        if user.is_league_staff or not user.display_name_changed_at:
            return None
        when = user.display_name_changed_at + RENAME_COOLDOWN
        return when.isoformat() if when > timezone.now() else None

    def validate_preferred_language(self, value: str) -> str:
        if value not in dict(settings.LANGUAGES):
            raise serializers.ValidationError("Unsupported language.")
        return value

    def validate_display_name(self, value: str) -> str:
        user: User = self.instance
        name = " ".join(value.split())
        if name == user.display_name:
            return name
        check_display_name(name, user)
        if self.get_display_name_next_change(user):
            raise serializers.ValidationError(
                f"You can change your name once every {RENAME_COOLDOWN.days} days."
            )
        return name

    def update(self, instance: User, validated_data):
        if validated_data.get("display_name", instance.display_name) != instance.display_name:
            instance.display_name_changed_at = timezone.now()
        return super().update(instance, validated_data)


RENAME_COOLDOWN = timezone.timedelta(days=7)
# Words only staff accounts may use in their name, so nobody poses as the league.
RESERVED_WORDS = ("staff", "admin", "official", "moderator", "referee")


def _staff_users():
    return User.objects.filter(
        Q(is_superuser=True) | Q(is_staff=True) | Q(staff_profile__isnull=False)
    )


def check_display_name(name: str, user: User | None = None) -> None:
    """A display name people see on the DC leaderboard, fan zone and shop: 2-30 characters,
    nobody else has it (any case), and fans can't pose as league staff."""
    if not 2 <= len(name) <= 30:
        raise serializers.ValidationError("Use 2 to 30 characters.")
    others = User.objects.exclude(pk=user.pk) if user and user.pk else User.objects.all()
    if others.filter(display_name__iexact=name).exists():
        raise serializers.ValidationError("That name is taken. Pick another.")
    if user and user.pk and user.is_league_staff:
        return
    folded = name.casefold()
    if any(word in folded for word in RESERVED_WORDS):
        raise serializers.ValidationError("That name is kept for league staff. Pick another.")


class LoginSerializer(serializers.Serializer):
    # Email, or the game UID linked to the account. ``email`` is kept as the field name so
    # older pages still work; ``login`` is the same thing under a clearer name.
    login = serializers.CharField(max_length=254, required=False)
    email = serializers.CharField(max_length=254, required=False)
    password = serializers.CharField(trim_whitespace=False)

    def validate(self, attrs):
        login = (attrs.get("login") or attrs.get("email") or "").strip()
        if not login:
            raise serializers.ValidationError({"login": ["Enter your email or game UID."]})
        attrs["login"] = login
        return attrs


class SignupSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)
    display_name = serializers.CharField(min_length=2, max_length=30)
    # "Do you play in the league?" Players give their game UID; staff confirm it.
    game_uid = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_game_uid(self, value: str) -> int | None:
        return clean_new_uid(value)

    def validate_display_name(self, value: str) -> str:
        name = " ".join(value.split())
        check_display_name(name)
        return name

    def validate(self, attrs):
        validate_new_password(
            attrs["password"], User(email=attrs["email"], display_name=attrs["display_name"])
        )
        return attrs


class GoogleSignupSerializer(serializers.Serializer):
    """The rest of a Google sign-up: Google gives the email, there's no password."""

    display_name = serializers.CharField(min_length=2, max_length=30)
    game_uid = serializers.CharField(max_length=20, required=False, allow_blank=True)

    validate_display_name = SignupSerializer.validate_display_name
    validate_game_uid = SignupSerializer.validate_game_uid


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(trim_whitespace=False)


class InviteSerializer(serializers.ModelSerializer):
    invited_by = serializers.StringRelatedField()
    is_open = serializers.BooleanField(read_only=True)
    link = serializers.SerializerMethodField()

    class Meta:
        model = Invite
        fields = [
            "id",
            "email",
            "role",
            "link",
            "invited_by",
            "expires_at",
            "accepted_at",
            "revoked_at",
            "is_open",
            "created_at",
        ]
        read_only_fields = ["expires_at", "accepted_at", "revoked_at", "created_at"]

    def get_link(self, invite: Invite) -> str | None:
        """The accept link, so a manager can also send it by hand (e.g. on WhatsApp)."""
        return f"{settings.FRONTEND_URL}/invite/{invite.token}" if invite.is_open else None

    def validate_email(self, value: str) -> str:
        value = value.strip().lower()
        team = self.context["team"]
        if Membership.objects.filter(team=team, user__email__iexact=value, is_active=True).exists():
            raise serializers.ValidationError("Already a member of this team.")
        return value

    def validate_role(self, value: str) -> str:
        user = self.context["request"].user
        if value == Membership.Role.MANAGER and not user.is_league_staff:
            raise serializers.ValidationError("Only league staff can invite managers.")
        return value


class InvitePublicSerializer(serializers.ModelSerializer):
    """What someone holding the invite link sees."""

    team = TeamRefSerializer(read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    account_exists = serializers.SerializerMethodField()

    class Meta:
        model = Invite
        fields = ["team", "email", "role", "expires_at", "is_open", "account_exists"]

    def get_account_exists(self, invite: Invite) -> bool:
        return User.objects.filter(email__iexact=invite.email).exists()


class InviteAcceptSerializer(serializers.Serializer):
    """Only needed when the invitee has no account yet."""

    password = serializers.CharField(required=False, trim_whitespace=False)
    display_name = serializers.CharField(required=False, max_length=80, allow_blank=True)


class MemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    game_uid = serializers.SerializerMethodField()

    class Meta:
        model = Membership
        fields = ["id", "email", "display_name", "game_uid", "role", "is_active", "created_at"]
        read_only_fields = ["created_at"]

    def get_game_uid(self, membership: Membership) -> str | None:
        player = getattr(membership.user, "player", None)
        return str(player.game_uid) if player else None

    def validate_role(self, value: str) -> str:
        user = self.context["request"].user
        if value == Membership.Role.MANAGER and not user.is_league_staff:
            raise serializers.ValidationError("Only league staff can make someone a manager.")
        return value


def clean_new_uid(value: str) -> int | None:
    """A game UID given at sign-up: digits, and not already someone else's."""
    value = (value or "").strip()
    if not value:
        return None
    if not value.isdigit():
        raise serializers.ValidationError("A game UID is digits only.")
    uid = int(value)
    if Player.objects.filter(game_uid=uid, user__isnull=False).exists():
        raise serializers.ValidationError("This UID is already linked to another account.")
    return uid


class LinkUidSerializer(serializers.Serializer):
    game_uid = serializers.CharField(max_length=20)

    def validate_game_uid(self, value: str) -> int:
        value = value.strip()
        if not value.isdigit():
            raise serializers.ValidationError("A game UID is digits only.")
        uid = int(value)
        user = self.context["request"].user
        mine = Player.objects.filter(user=user).first()
        if mine is not None and mine.game_uid != uid:
            raise serializers.ValidationError(
                f"You're already linked to {mine.display_name}. Ask league staff to change it."
            )
        if mine is not None:
            raise serializers.ValidationError("You're already linked to this UID.")
        # Another account having it is fine: the claim then waits for staff to decide.
        return uid


class PlayerClaimSerializer(serializers.ModelSerializer):
    user = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.display_name", read_only=True)
    game_uid = serializers.CharField(read_only=True)
    player_name = serializers.SerializerMethodField()
    reviewed_by = serializers.StringRelatedField()

    class Meta:
        model = PlayerClaim
        fields = [
            "id",
            "user",
            "user_name",
            "game_uid",
            "player_name",
            "status",
            "switched",
            "voided_bets",
            "reviewed_by",
            "reviewed_at",
            "created_at",
        ]

    def get_player_name(self, claim: PlayerClaim) -> str | None:
        player = Player.objects.filter(game_uid=claim.game_uid).first()
        return player.display_name if player else None


class StaffMemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(write_only=True)
    user = serializers.SerializerMethodField()

    class Meta:
        model = StaffProfile
        fields = ["id", "email", "user", "role", "created_at"]
        read_only_fields = ["created_at"]

    def get_user(self, profile: StaffProfile) -> dict:
        return {"id": profile.user_id, "email": profile.user.email}

    def validate_email(self, value: str) -> User:
        user = User.objects.annotate(e=Lower("email")).filter(e=value.strip().lower()).first()
        if user is None:
            raise serializers.ValidationError("No account with this email.")
        if StaffProfile.objects.filter(user=user).exists():
            raise serializers.ValidationError("Already on the staff.")
        return user

    def update(self, instance, validated_data):
        validated_data.pop("email", None)  # a staff entry can't be moved to another user
        return super().update(instance, validated_data)

    def create(self, validated_data):
        return StaffProfile.objects.create(
            user=validated_data["email"], role=validated_data.get("role", StaffProfile.Role.STAFF)
        )


def validate_new_password(password: str, user: User | None = None) -> None:
    try:
        password_validation.validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": list(exc.messages)}) from exc
