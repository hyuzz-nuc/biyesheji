from celery import shared_task

from .alerts import recompute_alerts


@shared_task
def recompute_alerts_task():
    return recompute_alerts()

