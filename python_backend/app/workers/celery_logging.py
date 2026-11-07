from __future__ import annotations

import logging
import time
from typing import Any

from celery.signals import task_failure, task_postrun, task_prerun, task_retry

from app.core.execution_logging import bind_celery_task_context, log_task_event

logger = logging.getLogger("app.celery.lifecycle")
_ACTIVE: dict[str, tuple[Any, float, str, str, str]] = {}


def _identity(task_name: str, args: tuple[Any, ...], kwargs: dict[str, Any]):
    values = dict(kwargs or {})
    positional = {
        "awc.process_chat_execution": ("execution_id",),
        "awc.process_ticket_chat_execution": ("execution_id",),
        "awc.execute_automation": ("execution_id",),
        "awc.resolve_support_ticket": ("ticket_id", "user_id", "tool_query"),
        "awc.ingest_document": ("file_id", "user_id"),
    }.get(task_name, ())
    for key, value in zip(positional, args or ()):
        values.setdefault(key, value)

    entity_map = {
        "awc.process_chat_execution": ("chat_execution", "execution_id"),
        "awc.process_ticket_chat_execution": ("ticket_chat_execution", "execution_id"),
        "awc.execute_automation": ("automation_execution", "execution_id"),
        "awc.resolve_support_ticket": ("ticket", "ticket_id"),
        "awc.ingest_document": ("document", "file_id"),
        "awc.poll_support_mailboxes": ("support_mailboxes", None),
        "awc.healthcheck": ("healthcheck", None),
    }
    entity_type, entity_key = entity_map.get(task_name, ("task", None))
    return (
        entity_type,
        values.get(entity_key) if entity_key else None,
        values.get("user_id"),
    )


@task_prerun.connect
def celery_task_started(sender=None, task_id=None, args=None, kwargs=None, **_):
    name = getattr(sender, "name", None) or "unknown"
    entity_type, entity_id, user_id = _identity(name, args or (), kwargs or {})
    token = bind_celery_task_context(
        task_name=name,
        task_id=task_id or "unknown",
        entity_type=entity_type,
        entity_id=entity_id,
        user_id=user_id,
        ticket_id=entity_id if entity_type == "ticket" else None,
    )
    _ACTIVE[str(task_id)] = (
        token,
        time.monotonic(),
        name,
        entity_type,
        str(entity_id or ""),
    )
    log_task_event(
        "TASK_STARTED",
        task_name=name,
        task_id=task_id or "unknown",
        entity_type=entity_type,
        entity_id=entity_id,
        status="started",
    )


@task_postrun.connect
def celery_task_finished(sender=None, task_id=None, state=None, retval=None, **_):
    active = _ACTIVE.pop(str(task_id), None)
    name = getattr(sender, "name", None) or (active[2] if active else "unknown")
    entity_type = active[3] if active else "task"
    entity_id = active[4] if active else None
    elapsed = (time.monotonic() - active[1]) * 1000 if active else None
    result_status = retval.get("status") if isinstance(retval, dict) else None
    status = (
        "failed"
        if state == "FAILURE" or result_status == "failed"
        else "completed"
        if state == "SUCCESS" and result_status not in {"missing"}
        else str(result_status or state or "finished").lower()
    )
    log_task_event(
        "TASK_FINISHED",
        task_name=name,
        task_id=task_id or "unknown",
        entity_type=entity_type,
        entity_id=entity_id,
        status=status,
        elapsed_ms=elapsed,
        details={"celery_state": state},
    )
    if active:
        from app.core.execution_logging import _CONTEXT

        _CONTEXT.reset(active[0])


@task_failure.connect
def celery_task_failed(task_id=None, exception=None, sender=None, einfo=None, **_):
    name = getattr(sender, "name", None) or "unknown"
    logger.error(
        "TASK_EXCEPTION task=%s task_id=%s exception_type=%s",
        name,
        task_id,
        type(exception).__name__ if exception else "unknown",
        exc_info=True,
    )


@task_retry.connect
def celery_task_retry(request=None, reason=None, **_):
    task = getattr(request, "task", None) or "unknown"
    log_task_event(
        "TASK_RETRYING",
        task_name=task,
        task_id=getattr(request, "id", "unknown"),
        status="retrying",
        details={"reason_type": type(reason).__name__ if reason else None},
    )
