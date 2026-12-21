"""The base every partner endpoint shares: key check, rate limit, cache, log, CSV, paging."""

from __future__ import annotations

import csv
import datetime as dt
import io
import json

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework.exceptions import ValidationError
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.utils.urls import replace_query_param
from rest_framework.views import APIView

from .auth import IsPartner, PartnerKeyAuthentication, check_rate, partner_of
from .models import PartnerCall, PartnerKey

PAGE_SIZE = 100
MAX_PAGE_SIZE = 500


def _flat(row, prefix: str = "") -> dict:
    out: dict = {}
    for k, v in (row or {}).items():
        name = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flat(v, f"{name}."))
        elif isinstance(v, list | tuple):
            out[name] = json.dumps(v, default=str)
        else:
            out[name] = v
    return out


class CSVRenderer(BaseRenderer):
    """``?format=csv``: a table's rows (``results`` or ``rows``) as CSV, nested keys dotted."""

    media_type = "text/csv"
    format = "csv"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        if isinstance(data, dict):
            rows = data.get("results", data.get("rows", [data]))
        else:
            rows = data or []
        flat = [_flat(r) if isinstance(r, dict) else {"value": r} for r in rows]
        columns: list[str] = []
        for r in flat:
            columns += [c for c in r if c not in columns]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=columns)
        writer.writeheader()
        writer.writerows(flat)
        return buf.getvalue().encode("utf-8")


def season_scope(key: PartnerKey) -> list[int] | None:
    """Season ids a key is limited to (its tournaments), or ``None`` for everything."""
    ids = list(key.tournaments.values_list("season_id", flat=True))
    return ids or None


def date_param(request, name: str) -> dt.date | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    value = parse_date(raw)
    if value is None:
        raise ValidationError({name: "Use a date like 2026-12-21."})
    return value


def since_param(request) -> dt.datetime | None:
    raw = request.query_params.get("updated_since")
    if not raw:
        return None
    value = parse_datetime(raw.replace(" ", "+"))
    if value is None:
        day = parse_date(raw)
        if day is None:
            raise ValidationError({"updated_since": "Use a time like 2026-12-21T10:00:00Z."})
        value = dt.datetime.combine(day, dt.time())
    if timezone.is_naive(value):
        value = timezone.make_aware(value, dt.UTC)
    return value


def paginate(request, items, serialize) -> dict:
    """``{count, next, previous, results}`` with ``?page=`` and ``?page_size=`` (max 500)."""
    try:
        page = max(1, int(request.query_params.get("page", 1)))
        size = int(request.query_params.get("page_size", PAGE_SIZE))
    except ValueError as exc:
        raise ValidationError({"page": "Pages are whole numbers."}) from exc
    size = min(max(1, size), MAX_PAGE_SIZE)
    count = items.count() if hasattr(items, "count") and not isinstance(items, list) else len(items)
    chunk = items[(page - 1) * size : page * size]
    url = request.build_absolute_uri()
    return {
        "count": count,
        "next": replace_query_param(url, "page", page + 1) if page * size < count else None,
        "previous": replace_query_param(url, "page", page - 1) if page > 1 else None,
        "results": serialize(chunk),
    }


class PartnerView(APIView):
    """Subclasses write ``payload(request, **kwargs)``; it is cached, limited and logged."""

    authentication_classes = [PartnerKeyAuthentication]
    permission_classes = [IsPartner]
    renderer_classes = [JSONRenderer, CSVRenderer]
    cost = 1  # calls counted against the hourly limit
    full_only = False  # needs a Full key
    cached = True

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        check_rate(request.auth, self.cost)

    def scope(self, request) -> list[int] | None:
        if not hasattr(request, "_partner_scope"):
            request._partner_scope = season_scope(request.auth)
        return request._partner_scope

    def get(self, request, **kwargs):
        if not self.cached:
            return Response(self.payload(request, **kwargs))
        key = request.auth
        scope = self.scope(request)
        name = "partner:{}:{}:{}".format(
            key.level,
            ",".join(map(str, sorted(scope))) if scope else "all",
            request.get_full_path(),
        )
        data = cache.get(name)
        if data is None:
            data = self.payload(request, **kwargs)
            cache.set(name, data, settings.PARTNER_API_CACHE_SECONDS)
        return Response(data)

    def payload(self, request, **kwargs):  # pragma: no cover - every endpoint has one
        raise NotImplementedError

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        key = partner_of(request)
        if key is not None:
            now = timezone.now()
            PartnerCall.objects.create(
                key=key,
                path=request.get_full_path()[:300],
                status=response.status_code,
                # Refused calls (over the limit) don't count; errors count as one.
                cost=0
                if response.status_code == 429
                else (self.cost if response.status_code < 400 else 1),
                at=now,
            )
            PartnerKey.objects.filter(pk=key.pk).update(last_used_at=now)
        return response
