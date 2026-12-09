"""Your data: download everything linked to your account, or delete the account.

Deleting keeps the league's history (match stats, Predictions ledger) but cuts it loose from
the person: the email, name, password, photos, team places and UID link go, named visit
statistics become anonymous, and the account can't sign in again. See /privacy.
"""

from __future__ import annotations

import datetime as dt
import decimal
import uuid

from django.contrib.auth.hashers import check_password
from django.db import models, transaction
from django.db.models.fields.files import FieldFile
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Invite, JoinRequest, Membership, PlayerClaim, User

EXPORT_LIMIT = 5000  # rows per kind, so one export can't run away
SECRET_WORDS = ("password", "token", "secret", "jti", "key")
SKIP_APPS = {"token_blacklist", "admin", "sessions", "contenttypes"}
DELETED_DOMAIN = "deleted.invalid"


def _value(v):
    if isinstance(v, FieldFile):
        return v.name or None
    if isinstance(v, dt.datetime | dt.date | dt.time):
        return v.isoformat()
    if isinstance(v, decimal.Decimal | uuid.UUID):
        return str(v)
    return v


def _row(obj: models.Model) -> dict:
    out = {}
    for f in obj._meta.concrete_fields:
        if any(w in f.name.lower() for w in SECRET_WORDS):
            continue
        out[f.name] = _value(getattr(obj, f.attname))
    return out


def export_data(user: User) -> dict:
    """Everything stored against this account, as plain JSON."""
    data: dict = {
        "exported_at": timezone.now().isoformat(),
        "about": "Your data from thedevelopmentleague.com. See /privacy for what each part is.",
        "account": _row(user),
    }
    for rel in User._meta.related_objects:
        model = rel.related_model
        if model._meta.app_label in SKIP_APPS:
            continue
        qs = model._default_manager.filter(**{rel.field.name: user})
        rows = [_row(o) for o in qs[:EXPORT_LIMIT]]
        if rows:
            key = f"{model._meta.app_label}.{model._meta.model_name}.{rel.field.name}"
            data[key] = rows
    return data


def delete_account(user: User) -> None:
    """Close the account for good (see the module note)."""
    from apps.analytics.models import PageView
    from apps.league.models import PhotoRequest, Player

    from .views import blacklist_all_tokens

    with transaction.atomic():
        old_email = user.email
        player = Player.objects.filter(user=user).first()
        if player is not None:
            for f in (player.photo, player.photo_cutout):
                if f:
                    f.delete(save=False)
            player.user = None
            player.save(update_fields=["user", "photo", "photo_cutout"])
            for req in PhotoRequest.objects.filter(player=player):
                if req.photo:
                    req.photo.delete(save=False)
            PhotoRequest.objects.filter(player=player).update(photo="")
        PageView.objects.filter(user=user).update(user=None)
        Membership.objects.filter(user=user).delete()
        PlayerClaim.objects.filter(user=user).delete()
        JoinRequest.objects.filter(user=user).delete()
        Invite.objects.filter(email__iexact=old_email).delete()
        user.email = f"deleted-{user.pk}@{DELETED_DOMAIN}"
        user.display_name = "Deleted user"
        user.first_name = user.last_name = ""
        user.set_unusable_password()
        user.is_active = False
        user.analytics_named = False
        user.save()
        blacklist_all_tokens(user)


class ExportView(APIView):
    """GET: a JSON file of everything linked to my account."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        response = Response(export_data(request.user))
        stamp = timezone.now().strftime("%Y-%m-%d")
        response["Content-Disposition"] = f'attachment; filename="tdl-my-data-{stamp}.json"'
        return response


class DeleteAccountView(APIView):
    """POST ``confirm: "DELETE"`` (and ``password`` if the account has one) to delete it."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .views import clear_auth_cookies

        user: User = request.user
        if user.is_league_staff:
            raise PermissionDenied("Staff accounts are removed by the Super Admin.")
        if str(request.data.get("confirm", "")).strip().upper() != "DELETE":
            raise ValidationError({"confirm": ["Type DELETE to confirm."]})
        if user.has_usable_password() and not check_password(
            str(request.data.get("password", "")), user.password
        ):
            raise ValidationError({"password": ["That password isn't right."]})
        delete_account(user)
        return clear_auth_cookies(Response(status=status.HTTP_204_NO_CONTENT))
