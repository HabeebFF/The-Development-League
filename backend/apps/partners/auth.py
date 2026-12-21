"""How a partner's key is checked, limited and logged."""

from __future__ import annotations

import datetime as dt
import math

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.db.models import Min, Sum
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.permissions import BasePermission

from .models import KEY_PREFIX, PartnerCall, PartnerKey, hash_key


class PartnerKeyAuthentication(BaseAuthentication):
    """``Authorization: Bearer tdl_live_...``. ``request.auth`` is the ``PartnerKey``."""

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != b"bearer":
            return None
        if len(parts) != 2:
            raise exceptions.AuthenticationFailed("Send the key as: Authorization: Bearer <key>")
        raw = parts[1].decode(errors="ignore")
        if not raw.startswith(KEY_PREFIX):
            raise exceptions.AuthenticationFailed("That is not a TDL partner key.")
        key = PartnerKey.objects.filter(key_hash=hash_key(raw)).first()
        if key is None:
            raise exceptions.AuthenticationFailed("Unknown key. Ask TDL staff for a new one.")
        state = key.state()
        if state != "active":
            raise exceptions.AuthenticationFailed(f"This key is {state}. Contact TDL staff.")
        return AnonymousUser(), key

    def authenticate_header(self, request):
        return 'Bearer realm="tdl-partner-api"'


def partner_of(request) -> PartnerKey | None:
    auth = getattr(request, "auth", None)
    return auth if isinstance(auth, PartnerKey) else None


class IsPartner(BasePermission):
    message = "A TDL partner key is needed."

    def has_permission(self, request, view) -> bool:
        key = partner_of(request)
        if key is None:
            return False
        if getattr(view, "full_only", False) and not key.is_full:
            self.message = "Your key's access level doesn't include this data (needs Full)."
            return False
        return True


def check_rate(key: PartnerKey, cost: int) -> None:
    """Raise 429 when this call would take the key past its calls per hour."""
    limit = settings.PARTNER_API_CALLS_PER_HOUR
    since = timezone.now() - dt.timedelta(hours=1)
    window = PartnerCall.objects.filter(key=key, at__gte=since)
    used = window.aggregate(n=Sum("cost"))["n"] or 0
    if used + cost <= limit:
        return
    oldest = window.aggregate(t=Min("at"))["t"] or timezone.now()
    wait = (oldest + dt.timedelta(hours=1) - timezone.now()).total_seconds()
    raise exceptions.Throttled(
        wait=max(1, math.ceil(wait)),
        detail=f"Limit is {limit} calls per hour for each key.",
    )
