import datetime as dt

from celery import shared_task
from django.utils import timezone

from .models import PartnerCall

KEEP_DAYS = 30


@shared_task
def purge_old_calls_task() -> int:
    """Partner calls are kept 30 days (Staff > Partners usage)."""
    cutoff = timezone.now() - dt.timedelta(days=KEEP_DAYS)
    deleted, _ = PartnerCall.objects.filter(at__lt=cutoff).delete()
    return deleted
