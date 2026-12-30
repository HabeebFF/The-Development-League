"""Socials: handles on My account and the Team page, post links, and the staff check queue."""

from __future__ import annotations

import datetime as dt

from django.conf import settings
from django.core import signing
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.league.models import Team
from common.permissions import IsStaff

from . import platforms, reach, services
from .models import Platform, SocialConnection, SocialHandle, SocialPost, SocialSettings
from .services import SocialError

WEEKS_SHOWN = 4


def _truthy(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _handle(h: SocialHandle | None) -> dict | None:
    if h is None:
        return None
    conn = getattr(h, "connection", None)
    return {
        "id": h.pk,
        "platform": h.platform,
        "handle": h.handle,
        "locked": h.locked,
        "connected": conn is not None,
        "last_sync_at": conn.last_sync_at if conn else None,
        "sync_error": conn.last_error if conn else "",
    }


def _handles(**owner) -> dict:
    found = services.handles_of(**owner)
    return {
        "instagram": _handle(found.get(Platform.INSTAGRAM)),
        "tiktok": _handle(found.get(Platform.TIKTOK)),
    }


def _team_name(h: SocialHandle) -> str | None:
    if h.team_id:
        return h.team.name
    team = h.player.current_team if h.player.current_team_id else None
    return team.name if team else None


def _post(p: SocialPost) -> dict:
    return {
        "id": p.pk,
        "platform": p.platform,
        "url": p.url,
        "week": p.week,
        "posted_at": p.posted_at,
        "caption": p.caption,
        "status": p.status,
        "checked_by": p.checked_by,
        "reason": p.reason,
        "handle": p.handle.handle,
        "owner": p.handle.owner_name,
        "owner_kind": "team" if p.handle.team_id else "player",
        "team": _team_name(p.handle),
        "created_at": p.created_at,
        "flag": p.flag,
        "flag_reason": p.flag_reason,
    }


def _weeks() -> list[dt.date]:
    week = services.this_week()
    return [week - dt.timedelta(days=7 * i) for i in range(WEEKS_SHOWN)]


def _settings() -> dict:
    conf = SocialSettings.get()
    return {
        "hashtag": conf.hashtag,
        "instagram_handle": conf.instagram_handle,
        "tiktok_handle": conf.tiktok_handle,
        "team_posts_per_week": conf.team_posts_per_week,
        "player_posts_per_week": conf.player_posts_per_week,
        "window": services.post_window(),
        "connect": {
            "instagram": platforms.configured(Platform.INSTAGRAM),
            "tiktok": platforms.configured(Platform.TIKTOK),
        },
    }


def _owner_block(kind: str, owner) -> dict:
    kw = {"team": owner} if kind == "team" else {"player": owner}
    handle_ids = list(SocialHandle.objects.filter(**kw).values_list("pk", flat=True))
    posts = SocialPost.objects.filter(handle_id__in=handle_ids, week__in=_weeks())
    return {
        "kind": kind,
        "id": owner.pk,
        "name": owner.name if kind == "team" else owner.display_name,
        "slug": owner.slug if kind == "team" else None,
        "handles": _handles(**kw),
        "weeks": services.progress(kind, owner.pk, _weeks()),
        "posts": [_post(p) for p in posts.select_related("handle__team", "handle__player")],
    }


def _set_handles(request, **owner) -> None:
    staff = request.user.is_league_staff
    errors = {}
    for key, platform in (("instagram", Platform.INSTAGRAM), ("tiktok", Platform.TIKTOK)):
        if key in request.data:
            try:
                services.set_handle(platform, request.data.get(key) or "", staff=staff, **owner)
            except SocialError as exc:
                errors[key] = str(exc)
    if errors:
        raise ValidationError(errors)


class MySocialsView(APIView):
    """GET: my handles, my team's handles, this month's posts and weekly progress.
    PUT: my own handles {instagram, tiktok}."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        player = services.player_of(request.user)
        team = player.current_team if player and player.current_team_id else None
        if team is None:
            from apps.dc.perks import team_of

            team = team_of(request.user)
        return Response(
            {
                "settings": _settings(),
                "open_weeks": services.open_weeks(),
                "me": _owner_block("player", player) if player and player.current_team_id else None,
                "team": _owner_block("team", team)
                if team and services.can_post_for_team(request.user, team)
                else None,
                "can_edit_team": bool(team and services.can_edit_team_handles(request.user, team)),
            }
        )

    def put(self, request):
        player = services.player_of(request.user)
        if player is None or not player.current_team_id:
            raise ValidationError({"detail": "Only players on a team's roster can add socials."})
        _set_handles(request, player=player)
        return self.get(request)


class TeamSocialsView(APIView):
    """PUT a team's handles (its manager or staff)."""

    permission_classes = [IsAuthenticated]

    def put(self, request, slug):
        team = get_object_or_404(Team, slug=slug)
        if not services.can_edit_team_handles(request.user, team):
            raise PermissionDenied("Only the team's manager can change its socials.")
        _set_handles(request, team=team)
        return Response({"handles": _handles(team=team)})


class PostsView(APIView):
    """POST {url, team?: slug, week?: YYYY-MM-DD}: add a post link."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        team = None
        if request.data.get("team"):
            team = get_object_or_404(Team, slug=request.data["team"])
        week = None
        if request.data.get("week"):
            try:
                week = dt.date.fromisoformat(str(request.data["week"]))
            except ValueError as exc:
                raise ValidationError({"week": "Pick a week."}) from exc
        try:
            post = services.add_post(
                request.user, request.data.get("url", ""), team=team, week=week
            )
        except SocialError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(_post(post), status=201)


class PostView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        post = get_object_or_404(SocialPost, pk=pk)
        try:
            services.remove_post(request.user, post)
        except SocialError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(status=204)


class PublicHandlesView(APIView):
    """Anyone: a team's accounts (shown on its page)."""

    permission_classes = []

    def get(self, request, slug):
        team = get_object_or_404(Team, slug=slug)
        return Response({"handles": _handles(team=team)})


# -- staff -----------------------------------------------------------------------------------------


class StaffQueueView(APIView):
    """GET ?status=PENDING&platform=IG: posts to check, oldest first."""

    permission_classes = [IsStaff]

    def get(self, request):
        status = request.query_params.get("status", SocialPost.Status.PENDING)
        rows = (
            SocialPost.objects.filter(flag=SocialPost.Flag.FLAGGED)
            if status == "FLAGGED"
            else SocialPost.objects.filter(status=status)
        ).select_related("handle__team", "handle__player__current_team")
        if request.query_params.get("platform") in Platform.values:
            rows = rows.filter(platform=request.query_params["platform"])
        rows = rows.order_by("created_at") if status == "PENDING" else rows.order_by("-updated_at")
        waiting = SocialPost.objects.filter(status=SocialPost.Status.PENDING)
        return Response(
            {
                "settings": _settings(),
                "counts": {
                    "waiting": waiting.count(),
                    "instagram": waiting.filter(platform=Platform.INSTAGRAM).count(),
                    "tiktok": waiting.filter(platform=Platform.TIKTOK).count(),
                    "flagged": SocialPost.objects.filter(flag=SocialPost.Flag.FLAGGED).count(),
                },
                "results": [_post(p) for p in rows[:100]],
            }
        )


class StaffReviewView(APIView):
    """POST {approve: bool, reason}."""

    permission_classes = [IsStaff]

    def post(self, request, pk):
        post = get_object_or_404(SocialPost, pk=pk)
        try:
            services.review(
                post,
                request.user,
                _truthy(request.data.get("approve")),
                request.data.get("reason", ""),
            )
        except SocialError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(_post(post))


class StaffSettingsView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        return Response(_settings())

    def put(self, request):
        conf = SocialSettings.get()
        for key in ("instagram_handle", "tiktok_handle", "hashtag"):
            if key in request.data:
                value = (request.data.get(key) or "").strip().lstrip("@#").lower()
                if value and not services.HANDLE_RE.match(value):
                    raise ValidationError({key: "Letters, numbers, dots and _ only."})
                if key == "hashtag" and not value:
                    raise ValidationError({key: "The hashtag can't be empty."})
                setattr(conf, key, value)
        for key in ("team_posts_per_week", "player_posts_per_week"):
            if key in request.data:
                try:
                    value = int(request.data[key])
                except (TypeError, ValueError) as exc:
                    raise ValidationError({key: "A number."}) from exc
                if not 1 <= value <= 14:
                    raise ValidationError({key: "Between 1 and 14."})
                setattr(conf, key, value)
        conf.save()
        return Response(_settings())


class StaffHandleView(APIView):
    """PUT {handle, locked}: change or unlock anyone's handle."""

    permission_classes = [IsStaff]

    def put(self, request, pk):
        h = get_object_or_404(SocialHandle, pk=pk)
        if "handle" in request.data:
            if not (request.data["handle"] or "").strip():
                raise ValidationError({"handle": "Type the new handle."})
            try:
                services.set_handle(
                    h.platform, request.data["handle"], team=h.team, player=h.player, staff=True
                )
            except SocialError as exc:
                raise ValidationError({"handle": str(exc)}) from exc
            h.refresh_from_db()
        if "locked" in request.data:
            h.locked = _truthy(request.data["locked"])
            h.save(update_fields=["locked", "updated_at"])
        return Response(_handle(h))


class StaffFlagView(APIView):
    """POST {fake: bool}: decide a flagged post. Clear = counts in full; fake = counts 0 and
    the account's reach counts 0 for that month."""

    permission_classes = [IsStaff]

    def post(self, request, pk):
        post = get_object_or_404(SocialPost, pk=pk)
        reach.decide(post, _truthy(request.data.get("fake")), request.user)
        return Response(_post(post))


class ReportView(APIView):
    """POST {reason}: anyone signed in can report a post whose numbers look bought."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        post = get_object_or_404(SocialPost, pk=pk, status=SocialPost.Status.APPROVED)
        made = reach.report(post, request.user, str(request.data.get("reason", "")))
        return Response({"reported": True, "new": made})


# -- connecting accounts -----------------------------------------------------------------------

CONNECT_SALT = "socials-connect"
PLATFORM_SLUGS = {"ig": Platform.INSTAGRAM, "tt": Platform.TIKTOK}


def _can_connect(user, h: SocialHandle) -> bool:
    if h.team_id:
        return services.can_edit_team_handles(user, h.team)
    return bool(h.player.user_id and h.player.user_id == user.pk)


class ConnectView(APIView):
    """POST {handle: id}: the sign-in page to connect that Instagram/TikTok account.
    DELETE {handle: id}: disconnect it (its posts stay; new numbers stop)."""

    permission_classes = [IsAuthenticated]

    def _handle(self, request) -> SocialHandle:
        h = get_object_or_404(
            SocialHandle.objects.select_related("team", "player"), pk=request.data.get("handle")
        )
        if not (_can_connect(request.user, h) or request.user.is_league_staff):
            raise PermissionDenied(
                "Only the account's owner (or the team's manager) can connect it."
            )
        return h

    def post(self, request):
        h = self._handle(request)
        if not platforms.configured(h.platform):
            raise ValidationError({"detail": "Connecting isn't set up yet. Paste links for now."})
        state = signing.dumps({"h": h.pk, "u": request.user.pk}, salt=CONNECT_SALT)
        return Response({"url": platforms.authorize_url(h.platform, state)})

    def delete(self, request):
        h = self._handle(request)
        SocialConnection.objects.filter(handle=h).delete()
        return Response(status=204)


class ConnectCallbackView(APIView):
    """Where Instagram/TikTok send the browser back after sign-in."""

    permission_classes = []
    authentication_classes = []

    def get(self, request, platform):
        back = f"{settings.FRONTEND_URL}/account"

        def done(**q):
            from urllib.parse import urlencode

            return HttpResponseRedirect(f"{back}?{urlencode(q)}")

        code = request.query_params.get("code")
        try:
            data = signing.loads(
                request.query_params.get("state", ""), salt=CONNECT_SALT, max_age=15 * 60
            )
        except signing.BadSignature:
            return done(connect_error="That sign-in link expired. Try Connect again.")
        h = SocialHandle.objects.select_related("team", "player").filter(pk=data.get("h")).first()
        if h is None or PLATFORM_SLUGS.get(platform) != h.platform:
            return done(connect_error="That account isn't registered any more.")
        if h.team_id:
            back = f"{settings.FRONTEND_URL}/team"
        if not code:
            return done(connect_error="Sign-in was cancelled.")
        from apps.accounts.models import User

        user = User.objects.filter(pk=data.get("u")).first()
        if user is None or not (_can_connect(user, h) or user.is_league_staff):
            return done(connect_error="You can't connect that account.")
        try:
            tokens = platforms.exchange(h.platform, code)
        except platforms.PlatformError:
            return done(connect_error="The sign-in didn't work. Try again.")
        if tokens.username and tokens.username != h.handle:
            return done(
                connect_error=f"You signed in as @{tokens.username}, but the handle here is "
                f"@{h.handle}. Sign in with @{h.handle}."
            )
        SocialConnection.objects.update_or_create(
            handle=h,
            defaults={
                "external_id": tokens.external_id,
                "access_token": tokens.access_token,
                "refresh_token": tokens.refresh_token,
                "expires_at": tokens.expires_at,
                "refresh_expires_at": tokens.refresh_expires_at,
                "connected_by": user,
                "last_error": "",
            },
        )
        services._lock(h)
        return done(connected=h.get_platform_display())
