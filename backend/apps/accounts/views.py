"""Sign-in, profile, invites, team members, game UID linking and staff management."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.tokens import default_token_generator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.league.models import Player, PlayerAlias, Team
from common.authentication import enforce_csrf
from common.permissions import IsStaff, IsSuperAdmin, IsTeamManagerOrStaff, IsTeamMemberOrStaff

from . import emails, google
from .models import Invite, Membership, PlayerClaim, StaffProfile, User
from .serializers import (
    GoogleSignupSerializer,
    InviteAcceptSerializer,
    InvitePublicSerializer,
    InviteSerializer,
    LinkUidSerializer,
    LoginSerializer,
    MemberSerializer,
    MeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    PlayerClaimSerializer,
    SignupSerializer,
    StaffMemberSerializer,
    validate_new_password,
)

# -- cookies -----------------------------------------------------------------------------------


def _cookie_args(max_age: int, path: str = "/") -> dict:
    return {
        "max_age": max_age,
        "path": path,
        "domain": settings.AUTH_COOKIE_DOMAIN,
        "secure": settings.AUTH_COOKIE_SECURE,
        "httponly": True,
        "samesite": settings.AUTH_COOKIE_SAMESITE,
    }


REFRESH_PATH = "/api/v1/auth/"


def set_auth_cookies(response: Response, refresh: RefreshToken) -> Response:
    jwt = settings.SIMPLE_JWT
    response.set_cookie(
        settings.AUTH_COOKIE_ACCESS,
        str(refresh.access_token),
        **_cookie_args(int(jwt["ACCESS_TOKEN_LIFETIME"].total_seconds())),
    )
    response.set_cookie(
        settings.AUTH_COOKIE_REFRESH,
        str(refresh),
        **_cookie_args(int(jwt["REFRESH_TOKEN_LIFETIME"].total_seconds()), REFRESH_PATH),
    )
    return response


def clear_auth_cookies(response: Response) -> Response:
    domain = settings.AUTH_COOKIE_DOMAIN
    response.delete_cookie(settings.AUTH_COOKIE_ACCESS, path="/", domain=domain)
    response.delete_cookie(settings.AUTH_COOKIE_REFRESH, path=REFRESH_PATH, domain=domain)
    return response


def signed_in(user: User, request, code: int = status.HTTP_200_OK) -> Response:
    response = Response(MeSerializer(user, context={"request": request}).data, status=code)
    return set_auth_cookies(response, RefreshToken.for_user(user))


# -- auth ----------------------------------------------------------------------------------------


class SiteView(APIView):
    """What the website needs before anyone signs in: is it open to visitors?"""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        return Response(
            {
                "public": settings.PUBLIC_SITE,
                "signup": settings.PUBLIC_SIGNUP,
                "predictions": settings.PREDICTIONS_ENABLED,
                "google_client_id": settings.GOOGLE_CLIENT_ID or None,
            }
        )


@method_decorator(ensure_csrf_cookie, name="get")
class CsrfView(APIView):
    """Sets the ``csrftoken`` cookie; the site calls this once before signing in."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        enforce_csrf(request)
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        login = data.validated_data["login"]
        by_uid = login.isdigit()
        email = email_for_uid(int(login)) if by_uid else login.lower()
        user = None
        if email:
            user = authenticate(request, email=email, password=data.validated_data["password"])
        if user is None:
            if by_uid:
                detail = (
                    "Wrong UID or password. Signing in with a UID only works once it is "
                    "linked to your account, and you signed up with a password."
                )
            else:
                detail = "Wrong email or password."
            return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        return signed_in(user, request)


def email_for_uid(uid: int) -> str | None:
    """The email of the account linked to game UID ``uid`` (or one of its other UIDs)."""
    player = Player.objects.filter(game_uid=uid, user__isnull=False).select_related("user").first()
    if player is None:
        alias = (
            PlayerAlias.objects.filter(game_uid=uid, player__user__isnull=False)
            .select_related("player__user")
            .first()
        )
        player = alias.player if alias else None
    return player.user.email if player else None


class SignupView(APIView):
    """Anyone can make an ordinary account (no team, not staff) when ``PUBLIC_SIGNUP`` is on."""

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "signup"

    def post(self, request):
        if not settings.PUBLIC_SIGNUP:
            raise NotFound()
        enforce_csrf(request)
        data = SignupSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=v["email"], password=v["password"], display_name=v["display_name"]
                )
                if v.get("game_uid"):
                    link_claim(PlayerClaim.objects.create(user=user, game_uid=v["game_uid"]))
        except IntegrityError as exc:  # the same email sent twice at once
            raise ValidationError(
                {"email": ["An account with this email already exists."]}
            ) from exc
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        return signed_in(user, request, status.HTTP_201_CREATED)


class GoogleView(APIView):
    """Continue with Google: signs in the account with that email, or makes one.

    A new account needs ``PUBLIC_SIGNUP`` and a display name; without a name the answer is
    ``needs_profile`` with Google's name as a suggestion, and the site asks for the rest
    (name, and the game UID if they play in the league). Google has checked the email
    belongs to them, so open team invites for it are accepted straight away.
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        if not settings.GOOGLE_CLIENT_ID:
            raise NotFound()
        enforce_csrf(request)
        try:
            who = google.verify(request.data.get("credential"))
        except google.GoogleError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=who["email"]).first()
        code = status.HTTP_200_OK
        if user is not None and not user.is_active:
            return Response({"detail": "This account is switched off."}, status=403)
        if user is None:
            if not settings.PUBLIC_SIGNUP:
                return Response(
                    {"detail": "There's no account for this Google email.", "code": "no_account"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not request.data.get("display_name"):
                return Response(
                    {"code": "needs_profile", "email": who["email"], "name": who["name"][:30]}
                )
            data = GoogleSignupSerializer(data=request.data)
            data.is_valid(raise_exception=True)
            v = data.validated_data
            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        email=who["email"], password=None, display_name=v["display_name"]
                    )
                    if v.get("game_uid"):
                        link_claim(PlayerClaim.objects.create(user=user, game_uid=v["game_uid"]))
            except IntegrityError as exc:  # the same sign-up sent twice at once
                raise ValidationError(
                    {"email": ["An account with this email already exists."]}
                ) from exc
            code = status.HTTP_201_CREATED
        accept_open_invites(user)
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        return signed_in(user, request, code)


def accept_open_invites(user: User) -> None:
    """Join the teams that invited this (checked) email address."""
    for invite in Invite.objects.filter(email__iexact=user.email):
        if not invite.is_open:
            continue
        with transaction.atomic():
            invite = Invite.objects.select_for_update().get(pk=invite.pk)
            if not invite.is_open:
                continue
            membership, _ = Membership.objects.get_or_create(
                user=user, team=invite.team, defaults={"role": invite.role}
            )
            if not membership.is_active or membership.role != invite.role:
                membership.is_active, membership.role = True, invite.role
                membership.save(update_fields=["is_active", "role"])
            invite.accepted_at = timezone.now()
            invite.save(update_fields=["accepted_at"])


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if not raw:
            return clear_auth_cookies(Response({"detail": "Not signed in."}, status=401))
        try:
            old = RefreshToken(raw)
            user = User.objects.get(pk=old["user_id"], is_active=True)
            old.blacklist()
        except (TokenError, User.DoesNotExist, KeyError):
            return clear_auth_cookies(Response({"detail": "Session expired."}, status=401))
        return set_auth_cookies(Response(status=204), RefreshToken.for_user(user))


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        return clear_auth_cookies(Response(status=204))


class PasswordResetView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        enforce_csrf(request)
        data = PasswordResetSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=data.validated_data["email"].strip(), is_active=True
        ).first()
        if user is not None and user.has_usable_password():
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            emails.send_password_reset(user, uid, default_token_generator.make_token(user))
        # Same answer either way, so the endpoint can't be used to find accounts.
        return Response(status=204)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        enforce_csrf(request)
        data = PasswordResetConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            pk = force_str(urlsafe_base64_decode(data.validated_data["uid"]))
            user = User.objects.get(pk=pk, is_active=True)
        except (ValueError, TypeError, OverflowError, User.DoesNotExist):
            user = None
        if user is None or not default_token_generator.check_token(
            user, data.validated_data["token"]
        ):
            return Response({"detail": "This reset link is invalid or has expired."}, status=400)
        validate_new_password(data.validated_data["new_password"], user)
        user.set_password(data.validated_data["new_password"])
        user.save(update_fields=["password"])
        blacklist_all_tokens(user)
        return Response(status=204)


def blacklist_all_tokens(user: User) -> None:
    """Sign the user out everywhere (after a password change)."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


# -- me ------------------------------------------------------------------------------------------


class MeView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MeSerializer
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user


class LinkUidView(APIView):
    """Link this account to a game UID (a fan switching to player, from My account): straight
    away, or for staff to decide when another account already has it.

    GET ?uid= shows who that UID is and what linking would do, before they confirm. An account
    already linked to a player changes UID only through staff.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = LinkUidSerializer(
            data={"game_uid": request.query_params.get("uid", "")}, context={"request": request}
        )
        data.is_valid(raise_exception=True)
        return Response(uid_preview(request.user, data.validated_data["game_uid"]))

    def post(self, request):
        data = LinkUidSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            PlayerClaim.objects.filter(user=request.user, status=PlayerClaim.Status.PENDING).update(
                status=PlayerClaim.Status.REJECTED, reviewed_at=timezone.now()
            )
            claim = PlayerClaim.objects.create(
                user=request.user, game_uid=data.validated_data["game_uid"], switched=True
            )
            link_claim(claim)  # automatic unless another account has this UID
        return Response(PlayerClaimSerializer(claim).data, status=status.HTTP_201_CREATED)


def uid_preview(user: User, uid: int) -> dict:
    """Who game UID ``uid`` is, and what linking ``user`` to it would do."""
    from apps.predictions.markets import blocked_open_picks, open_pick_summary
    from apps.results.models import PlayerCard, PlayerMatchResult

    player = Player.objects.select_related("current_team").filter(game_uid=uid).first()
    taken = bool(player and player.user_id and player.user_id != user.pk)
    about = None
    if player is not None:
        played = PlayerMatchResult.objects.filter(player=player)
        last = (
            played.order_by("-match__match_day__date")
            .values_list("match__match_day__date", flat=True)
            .first()
        )
        card = PlayerCard.objects.filter(player=player).order_by("-week").first()
        team = player.current_team
        about = {
            "name": player.display_name,
            "team": {"name": team.name, "tag": team.tag, "slug": team.slug} if team else None,
            "role": (card.role if card else player.card_role) or None,
            "overall": card.overall if card else None,
            "matches": played.count(),
            "last_played": last,
        }
    picks = [] if taken else open_pick_summary(*blocked_open_picks(user, player))
    return {
        "game_uid": str(uid),
        "player": about,
        "taken": taken,
        "voids": picks,
        "refund": sum(p["stake"] for p in picks),
    }


# -- invites and members ---------------------------------------------------------------------------


class TeamScopedMixin:
    def get_team(self) -> Team:
        if not hasattr(self, "_team"):
            self._team = get_object_or_404(Team, slug=self.kwargs["slug"])
        return self._team


class TeamInviteViewSet(
    TeamScopedMixin,
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """A team's invites. DELETE revokes an open invite."""

    permission_classes = [IsTeamManagerOrStaff]
    serializer_class = InviteSerializer

    def get_queryset(self):
        return Invite.objects.filter(team=self.get_team()).select_related("invited_by")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "team": self.get_team()}

    def perform_create(self, serializer):
        team = self.get_team()
        Invite.objects.filter(
            team=team, email__iexact=serializer.validated_data["email"], accepted_at__isnull=True
        ).update(revoked_at=timezone.now())
        invite = serializer.save(team=team, invited_by=self.request.user)
        transaction.on_commit(lambda: emails.send_invite(invite))

    def perform_destroy(self, invite: Invite):
        if invite.accepted_at is not None:
            raise ValidationError("This invite was already accepted.")
        invite.revoked_at = timezone.now()
        invite.save(update_fields=["revoked_at"])


class InviteView(APIView):
    """GET: what the invite is for. POST: accept it (signing up if needed)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "invite_accept"

    def get_invite(self, token: str) -> Invite:
        return get_object_or_404(Invite.objects.select_related("team"), token=token)

    def get(self, request, token: str):
        return Response(InvitePublicSerializer(self.get_invite(token)).data)

    def post(self, request, token: str):
        invite = self.get_invite(token)
        if not invite.is_open:
            return Response({"detail": "This invite has expired or was withdrawn."}, status=400)

        created = False
        if request.user.is_authenticated:
            user = request.user
            if user.email.lower() != invite.email.lower():
                return Response(
                    {"detail": f"This invite is for {invite.email}. Sign in with that email."},
                    status=403,
                )
        else:
            enforce_csrf(request)
            if User.objects.filter(email__iexact=invite.email).exists():
                return Response(
                    {"detail": "An account with this email exists. Sign in, then accept."},
                    status=400,
                )
            data = InviteAcceptSerializer(data=request.data)
            data.is_valid(raise_exception=True)
            password = data.validated_data.get("password")
            if not password:
                raise ValidationError({"password": ["Choose a password."]})
            validate_new_password(password, User(email=invite.email))
            created = True

        with transaction.atomic():
            invite = Invite.objects.select_for_update().get(pk=invite.pk)
            if not invite.is_open:
                return Response({"detail": "This invite was already used."}, status=400)
            if created:
                user = User.objects.create_user(
                    email=invite.email.lower(),
                    password=password,
                    display_name=data.validated_data.get("display_name", ""),
                )
            membership, _ = Membership.objects.get_or_create(
                user=user, team=invite.team, defaults={"role": invite.role}
            )
            if not membership.is_active or membership.role != invite.role:
                membership.is_active = True
                membership.role = invite.role
                membership.save(update_fields=["is_active", "role"])
            invite.accepted_at = timezone.now()
            invite.save(update_fields=["accepted_at"])

        if created:
            return signed_in(user, request, status.HTTP_201_CREATED)
        return Response(MeSerializer(user, context={"request": request}).data)


class TeamMemberViewSet(
    TeamScopedMixin,
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Everyone on the team can list members; managers and staff change them.

    DELETE deactivates the membership (history is kept).
    """

    permission_classes = [IsTeamManagerOrStaff]
    serializer_class = MemberSerializer
    http_method_names = ["get", "patch", "delete"]

    def get_permissions(self):
        if self.action == "list":
            return [IsTeamMemberOrStaff()]
        return [IsTeamManagerOrStaff()]

    def get_queryset(self):
        return Membership.objects.filter(team=self.get_team()).select_related(
            "user", "user__player"
        )

    def _check_not_last_manager(self, membership: Membership, new_role=None, active=True):
        losing = membership.role == Membership.Role.MANAGER and (
            not active or (new_role and new_role != Membership.Role.MANAGER)
        )
        if not losing or self.request.user.is_league_staff:
            return
        others = Membership.objects.filter(
            team=membership.team, role=Membership.Role.MANAGER, is_active=True
        ).exclude(pk=membership.pk)
        if not others.exists():
            raise ValidationError("A team needs at least one manager.")

    def perform_update(self, serializer):
        self._check_not_last_manager(
            serializer.instance,
            serializer.validated_data.get("role"),
            serializer.validated_data.get("is_active", True),
        )
        serializer.save()

    def perform_destroy(self, membership: Membership):
        self._check_not_last_manager(membership, active=False)
        membership.is_active = False
        membership.save(update_fields=["is_active"])


def link_claim(claim: PlayerClaim, reviewer: User | None = None) -> bool:
    """Link the claim's account to the player with that game UID (made if new) and mark the
    claim approved. Returns False, changing nothing, when another account has that UID: staff
    then decide. ``reviewer`` is None when it happened automatically at sign-up."""
    with transaction.atomic():
        player = Player.objects.select_for_update().filter(game_uid=claim.game_uid).first()
        if player and player.user_id and player.user_id != claim.user_id:
            return False
        Player.objects.filter(user=claim.user).exclude(game_uid=claim.game_uid).update(user=None)
        if player is None:
            name = claim.user.display_name or claim.user.email.split("@")[0]
            player = Player(
                game_uid=claim.game_uid,
                current_name_raw=name,
                display_name=name,
                search_name=name.casefold(),
            )
        player.user = claim.user
        player.save()
        # Open predictions on themselves, their team or a team-mate come back as refunds.
        from apps.predictions.markets import withdraw_blocked

        claim.voided_bets = len(withdraw_blocked(claim.user, player))
        claim.status = PlayerClaim.Status.APPROVED
        claim.reviewed_by = reviewer
        claim.reviewed_at = timezone.now()
        claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "voided_bets"])
        # DC they earned in matches before linking is paid now.
        from apps.dc.tasks import pay_waiting_task

        transaction.on_commit(lambda pid=player.pk: pay_waiting_task.delay(pid))
    return True


# -- staff: UID claims and the staff list ---------------------------------------------


class PlayerClaimViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStaff]
    serializer_class = PlayerClaimSerializer

    def get_queryset(self):
        qs = PlayerClaim.objects.select_related("user", "reviewed_by")
        wanted = self.request.query_params.get("status")
        return qs.filter(status=wanted) if wanted else qs

    def _review(self, claim: PlayerClaim, approved: bool) -> Response:
        if claim.status != PlayerClaim.Status.PENDING:
            raise ValidationError("This claim was already reviewed.")
        with transaction.atomic():
            if approved:
                if not link_claim(claim, self.request.user):
                    raise ValidationError("This UID is already linked to another account.")
            else:
                claim.status = PlayerClaim.Status.REJECTED
                claim.reviewed_by = self.request.user
                claim.reviewed_at = timezone.now()
                claim.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        return Response(PlayerClaimSerializer(claim).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._review(self.get_object(), approved=True)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._review(self.get_object(), approved=False)

    @action(detail=True, methods=["post"])
    def unlink(self, request, pk=None):
        """Undo an approval (automatic or not): the account is no longer that player."""
        claim = self.get_object()
        if claim.status != PlayerClaim.Status.APPROVED:
            raise ValidationError("Only an approved UID can be unlinked.")
        with transaction.atomic():
            Player.objects.filter(user=claim.user, game_uid=claim.game_uid).update(user=None)
            claim.status = PlayerClaim.Status.REJECTED
            claim.reviewed_by = request.user
            claim.reviewed_at = timezone.now()
            claim.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        return Response(PlayerClaimSerializer(claim).data)


class StaffViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Super Admin only: who is league staff or analyst."""

    permission_classes = [IsSuperAdmin]
    serializer_class = StaffMemberSerializer
    queryset = StaffProfile.objects.select_related("user").order_by("user__email")
    http_method_names = ["get", "post", "patch", "delete"]
