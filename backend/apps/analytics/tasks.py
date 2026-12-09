"""Celery tasks for visitor analytics."""

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import PageView

KEEP_DAYS = 400  # about 13 months
NAMED_DAYS = 90  # visits linked to an account are made anonymous after this


@shared_task
def purge_old_views_task() -> int:
    """Nightly: drop page views older than about 13 months to keep the database small, and
    unlink visits older than 90 days from the accounts that made them (see /privacy)."""
    now = timezone.now()
    PageView.objects.filter(
        user__isnull=False, created_at__lt=now - timedelta(days=NAMED_DAYS)
    ).update(user=None)
    deleted, _ = PageView.objects.filter(created_at__lt=now - timedelta(days=KEEP_DAYS)).delete()
    return deleted
