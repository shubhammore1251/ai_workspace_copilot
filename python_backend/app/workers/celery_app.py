from urllib.parse import urlparse
import ssl

from celery import Celery

from app.core.logging_config import configure_logging
from app.core.config import settings

configure_logging()

# Register structured task lifecycle signal handlers before workers start.
from app.workers import celery_logging as _celery_logging  # noqa: F401


redis_url = settings.redis_url
redis_scheme = urlparse(redis_url).scheme

celery_app = Celery(
    "ai_workspace_copilot",
    broker=redis_url,
    backend=redis_url,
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
)

# Enable TLS only when connecting to a Redis endpoint using rediss://.
# Local Docker Redis uses redis:// and does not support TLS.
if redis_scheme == "rediss":
    redis_ssl_options = {
        "ssl_cert_reqs": ssl.CERT_REQUIRED,
    }

    celery_app.conf.update(
        broker_use_ssl=redis_ssl_options,
        redis_backend_use_ssl=redis_ssl_options,
    )
