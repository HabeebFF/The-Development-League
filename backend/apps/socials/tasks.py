from celery import shared_task


@shared_task
def recheck_tiktok_task() -> int:
    """Last 5 weeks' approved TikTok posts: mark the ones deleted since."""
    import datetime as dt

    from . import services

    week = services.this_week()
    return services.recheck_tiktok([week - dt.timedelta(days=7 * i) for i in range(5)])


@shared_task
def sync_task() -> dict:
    """06:00 Lagos: pull every connected account's posts and numbers."""
    from . import sync

    return sync.sync_all()
