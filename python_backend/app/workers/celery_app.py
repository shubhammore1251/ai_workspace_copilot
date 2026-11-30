from celery import Celery

from app.core.logging_config import configure_logging
from app.core.config import settings

import ssl

configure_logging()

# Register structured task lifecycle signal handlers before workers start.
from app.workers import celery_logging as _celery_logging  # noqa: F401

celery_app = Celery(
    "ai_workspace_copilot",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_default_queue=settings.celery_task_default_queue,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    worker_hijack_root_logger=False,
    task_soft_time_limit=900,
    task_time_limit=960,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "poll-support-mailboxes": {
            "task": "awc.poll_support_mailboxes",
            "schedule": max(60, settings.support_email_poll_interval_seconds),
        },
        "refresh-support-insights-hourly": {
            "task": "awc.schedule_support_insights_refreshes",
            "schedule": max(60, settings.support_insights_refresh_interval_seconds),
        },
    },
    broker_use_ssl={
        "ssl_cert_reqs": ssl.CERT_REQUIRED,
    },
    redis_backend_use_ssl={
        "ssl_cert_reqs": ssl.CERT_REQUIRED,
    },
)
