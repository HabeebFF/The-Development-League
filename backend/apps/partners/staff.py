"""Staff > Partners: make, pause, rotate and revoke partner keys, and see their usage."""

from __future__ import annotations

import datetime as dt

from django.conf import settings
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tournaments.models import Tournament
from common.permissions import IsStaff

from .models import PartnerKey


class PartnerKeySerializer(serializers.ModelSerializer):
    tournaments = serializers.SlugRelatedField(
        many=True, slug_field="slug", queryset=Tournament.objects.all(), required=False
    )
    state = serializers.SerializerMethodField()
    calls_today = serializers.SerializerMethodField()
    calls_this_hour = serializers.SerializerMethodField()

    class Meta:
        model = PartnerKey
        fields = [
            "id",
            "name",
            "contact_email",
            "level",
            "tournaments",
            "active",
            "expires_on",
            "note",
            "key_hint",
            "state",
            "created_at",
            "rotated_at",
            "revoked_at",
            "last_used_at",
            "calls_today",
            "calls_this_hour",
        ]
        read_only_fields = ["key_hint", "created_at", "rotated_at", "revoked_at", "last_used_at"]

    def get_state(self, key: PartnerKey) -> str:
        return key.state()

    def _sum(self, key: PartnerKey, since) -> int:
        return key.calls.filter(at__gte=since).aggregate(n=Sum("cost"))["n"] or 0

    def get_calls_today(self, key: PartnerKey) -> int:
        start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
        return self._sum(key, start)

    def get_calls_this_hour(self, key: PartnerKey) -> int:
        return self._sum(key, timezone.now() - dt.timedelta(hours=1))


def _list() -> dict:
    keys = PartnerKey.objects.prefetch_related("tournaments")
    return {
        "calls_per_hour": settings.PARTNER_API_CALLS_PER_HOUR,
        "tournaments": list(
            Tournament.objects.order_by("-starts_on", "-pk").values("slug", "name")
        ),
        "partners": PartnerKeySerializer(keys, many=True).data,
    }


class StaffPartnersView(APIView):
    """List keys, or make one: the answer has ``key``, shown this once only."""

    permission_classes = [IsStaff]

    def get(self, request):
        return Response(_list())

    def post(self, request):
        ser = PartnerKeySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        key = PartnerKey(created_by=request.user)
        raw = key.set_key()
        for field, value in ser.validated_data.items():
            if field != "tournaments":
                setattr(key, field, value)
        key.save()
        key.tournaments.set(ser.validated_data.get("tournaments", []))
        return Response(
            {"partner": PartnerKeySerializer(key).data, "key": raw},
            status=status.HTTP_201_CREATED,
        )


class StaffPartnerView(APIView):
    """Change a key's name, level, tournaments, pause (``active``) or end date; DELETE revokes."""

    permission_classes = [IsStaff]

    def patch(self, request, pk: int):
        key = get_object_or_404(PartnerKey, pk=pk, revoked_at__isnull=True)
        ser = PartnerKeySerializer(key, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(PartnerKeySerializer(key).data)

    def delete(self, request, pk: int):
        key = get_object_or_404(PartnerKey, pk=pk)
        if not key.revoked_at:
            key.revoked_at = timezone.now()
            key.active = False
            key.save(update_fields=["revoked_at", "active"])
        return Response(PartnerKeySerializer(key).data)


class StaffRotateView(APIView):
    """A new key for the partner; the old one stops working at once."""

    permission_classes = [IsStaff]

    def post(self, request, pk: int):
        key = get_object_or_404(PartnerKey, pk=pk, revoked_at__isnull=True)
        raw = key.set_key()
        key.rotated_at = timezone.now()
        key.save(update_fields=["key_hash", "key_hint", "rotated_at"])
        return Response({"partner": PartnerKeySerializer(key).data, "key": raw})


class StaffUsageView(APIView):
    """Calls per day for the last 14 days, and the last 50 calls."""

    permission_classes = [IsStaff]

    def get(self, request, pk: int):
        key = get_object_or_404(PartnerKey, pk=pk)
        since = timezone.now() - dt.timedelta(days=14)
        days = (
            key.calls.filter(at__gte=since)
            .annotate(day=TruncDate("at"))
            .values("day")
            .annotate(calls=Count("id"), cost=Sum("cost"))
            .order_by("day")
        )
        recent = key.calls.order_by("-at")[:50]
        return Response(
            {
                "partner": PartnerKeySerializer(key).data,
                "days": list(days),
                "recent": [
                    {"at": c.at, "path": c.path, "status": c.status, "cost": c.cost} for c in recent
                ],
            }
        )
