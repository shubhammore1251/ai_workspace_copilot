"""Inngest functions for every background job.

All handlers are plain ``def`` functions: the Inngest SDK runs those in a
thread pool, so blocking database, Redis and LLM calls never stall the
FastAPI event loop.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Callable

import inngest
import inngest.fast_api

from app.core.config import settings
from app.core.execution_logging import execution_log_context
from app.core.limiter import limiter
from app.db.session import SessionLocal
from app.inngest_client import (
    AUTOMATION_EVENT,
    DOCUMENT_INGEST_EVENT,
    INSIGHTS_REFRESH_EVENT,
    TICKET_ACTION_EVENT,
    TICKET_CHAT_EVENT,
    TICKET_RESOLUTION_EVENT,
    inngest_client,
)
from app.models import (
    FileRecord,
    SupportTicket,
    TicketChatExecution,
    TicketWorkflowRun,
)
from app.models.automation_rule import AutomationExecution
from app.workers import tasks


def _run(ctx: inngest.ContextSync, name: str, job: Callable[[], Any]) -> Any:
    """Run ``job`` as one memoized step and surface failures in the dashboard."""

    def step() -> Any:
        with execution_log_context(
            user_id=ctx.event.data.get("user_id"),
            workflow=name,
            execution_id=ctx.run_id,
        ):
            return job()

    result = ctx.step.run(name, step)
    # The jobs record their own errors and return a status instead of raising.
    if isinstance(result, dict) and result.get("status") == "failed":
        raise inngest.NonRetriableError(
            f"{name} failed; see the application logs for run {ctx.run_id}"
        )
    return result


def _original_data(ctx: inngest.ContextSync) -> dict[str, Any]:
    """Return the triggering event's data inside an ``on_failure`` handler."""
    return dict((ctx.event.data.get("event") or {}).get("data") or {})


def _per_record(field: str, total: int) -> list[inngest.Concurrency]:
    """One run at a time per record, with an overall ceiling to protect memory."""
    return [
        inngest.Concurrency(limit=1, key=f"event.data.{field}"),
        inngest.Concurrency(limit=total),
    ]


# Ticket chat -----------------------------------------------------------------


def _fail_chat_execution(ctx: inngest.ContextSync) -> None:
    """Never leave the UI polling an execution whose run has died."""
    execution_id = uuid.UUID(_original_data(ctx)["execution_id"])
    with SessionLocal() as db:
        execution = db.get(TicketChatExecution, execution_id)
        if execution is None or execution.status in {"completed", "failed"}:
            return
        execution.status = "failed"
        execution.error_message = "The request could not be completed. Please retry."
        execution.completed_at = datetime.now(timezone.utc)
        db.commit()


# retries=0 on jobs that can write to Gmail, Slack or HubSpot: a blind rerun
# could repeat the external action.
@inngest_client.create_function(
    fn_id="ticket-chat-process-execution",
    trigger=inngest.TriggerEvent(event=TICKET_CHAT_EVENT),
    concurrency=_per_record("execution_id", 5),
    retries=0,
    on_failure=_fail_chat_execution,
)
def process_ticket_chat(ctx: inngest.ContextSync) -> Any:
    return _run(
        ctx,
        "process-ticket-chat-execution",
        lambda: tasks._process_ticket_chat_execution(
            ctx.event.data["execution_id"], task_id=ctx.run_id
        ),
    )


@inngest_client.create_function(
    fn_id="ticket-action-execute",
    trigger=inngest.TriggerEvent(event=TICKET_ACTION_EVENT),
    concurrency=_per_record("execution_id", 5),
    retries=0,
    on_failure=_fail_chat_execution,
)
def execute_ticket_action(ctx: inngest.ContextSync) -> Any:
    return _run(
        ctx,
        "execute-ticket-action",
        lambda: tasks.execute_ticket_structured_action(
            ctx.event.data["execution_id"], task_id=ctx.run_id
        ),
    )


# Automations -----------------------------------------------------------------


def _fail_automation(ctx: inngest.ContextSync) -> None:
    execution_id = uuid.UUID(_original_data(ctx)["execution_id"])
    with SessionLocal() as db:
        execution = db.get(AutomationExecution, execution_id)
        if execution is None or execution.status not in {"queued", "approved", "running"}:
            return
        execution.status = "failed"
        execution.error = "The background run stopped unexpectedly."
        execution.detail = (
            "Delivery outcome is uncertain. Verify the action in the connected "
            "service before retrying."
        )
        execution.completed_at = datetime.now(timezone.utc)
        db.commit()


@inngest_client.create_function(
    fn_id="automation-execute",
    trigger=inngest.TriggerEvent(event=AUTOMATION_EVENT),
    concurrency=_per_record("execution_id", 5),
    retries=0,
    on_failure=_fail_automation,
)
def run_automation(ctx: inngest.ContextSync) -> Any:
    return _run(
        ctx,
        "execute-automation",
        lambda: tasks.execute_automation(
            ctx.event.data["execution_id"], task_id=ctx.run_id
        ),
    )


# Draft generation ------------------------------------------------------------


def _fail_resolution(ctx: inngest.ContextSync) -> None:
    data = _original_data(ctx)
    message = "Could not generate the response draft. No customer message was sent."
    with SessionLocal() as db:
        run_id = data.get("workflow_run_id")
        run = db.get(TicketWorkflowRun, uuid.UUID(run_id)) if run_id else None
        if run is None or run.status not in {"queued", "running"}:
            return
        run.status = "failed"
        run.error_message = message
        run.completed_at = datetime.now(timezone.utc)
        ticket = db.get(SupportTicket, run.ticket_id)
        if ticket is not None:
            ticket.resolution = {
                **(ticket.resolution or {}),
                "execution_status": "failed",
                "draft_status": "failed",
                "execution_error": message,
            }
        db.commit()


@inngest_client.create_function(
    fn_id="ticket-resolution-draft",
    trigger=inngest.TriggerEvent(event=TICKET_RESOLUTION_EVENT),
    concurrency=_per_record("ticket_id", 3),
    retries=1,
    on_failure=_fail_resolution,
)
def draft_ticket_resolution(ctx: inngest.ContextSync) -> Any:
    data = ctx.event.data
    return _run(
        ctx,
        "resolve-support-ticket",
        lambda: tasks.resolve_support_ticket(
            data["ticket_id"],
            data["user_id"],
            tool_query=data.get("tool_query"),
            draft_instructions=data.get("draft_instructions"),
            workflow_run_id=data.get("workflow_run_id"),
            task_id=ctx.run_id,
        ),
    )


# Documents -------------------------------------------------------------------


def _fail_ingestion(ctx: inngest.ContextSync) -> None:
    file_id = uuid.UUID(_original_data(ctx)["file_id"])
    with SessionLocal() as db:
        record = db.get(FileRecord, file_id)
        if record is None or record.ingestion_status != "processing":
            return
        record.ingestion_status = "failed"
        record.artifact_metadata = {
            **(record.artifact_metadata or {}),
            "ingestion": {
                "stage": "failed",
                "progress": 0,
                "error": "Document processing stopped. Please retry.",
            },
        }
        db.commit()


@inngest_client.create_function(
    fn_id="document-ingest",
    trigger=inngest.TriggerEvent(event=DOCUMENT_INGEST_EVENT),
    # One document at a time: ingestion now shares the API process's memory.
    concurrency=_per_record("file_id", 1),
    retries=1,
    on_failure=_fail_ingestion,
)
def ingest_document(ctx: inngest.ContextSync) -> Any:
    return _run(
        ctx,
        "ingest-document",
        lambda: tasks.ingest_document(
            ctx.event.data["file_id"], ctx.event.data["user_id"]
        ),
    )


# Insights and scheduled jobs -------------------------------------------------


@inngest_client.create_function(
    fn_id="support-insights-refresh",
    trigger=inngest.TriggerEvent(event=INSIGHTS_REFRESH_EVENT),
    concurrency=_per_record("user_id", 2),
    retries=1,
)
def refresh_insights(ctx: inngest.ContextSync) -> Any:
    data = ctx.event.data
    return _run(
        ctx,
        "refresh-support-insights",
        lambda: tasks.refresh_support_insights(
            data["user_id"], int(data["period_days"]), data["fingerprint"]
        ),
    )


def _cron(seconds: int) -> str:
    """Convert a configured interval to cron syntax (one minute to one day)."""
    minutes = max(1, seconds // 60)
    if minutes < 60:
        return f"*/{minutes} * * * *"
    hours = minutes // 60
    return f"0 */{hours} * * *" if hours < 24 else "0 0 * * *"


@inngest_client.create_function(
    fn_id="support-mailboxes-poll",
    trigger=inngest.TriggerCron(
        cron=_cron(settings.support_email_poll_interval_seconds)
    ),
    concurrency=[inngest.Concurrency(limit=1)],
    retries=0,
)
def poll_mailboxes(ctx: inngest.ContextSync) -> Any:
    return _run(ctx, "poll-support-mailboxes", tasks.poll_support_mailboxes_task)


@inngest_client.create_function(
    fn_id="support-insights-schedule",
    trigger=inngest.TriggerCron(
        cron=_cron(settings.support_insights_refresh_interval_seconds)
    ),
    concurrency=[inngest.Concurrency(limit=1)],
    retries=0,
)
def schedule_insights(ctx: inngest.ContextSync) -> Any:
    return _run(
        ctx, "schedule-insights-refreshes", tasks.schedule_support_insights_refreshes
    )


FUNCTIONS = [
    process_ticket_chat,
    execute_ticket_action,
    run_automation,
    draft_ticket_resolution,
    ingest_document,
    refresh_insights,
    poll_mailboxes,
    schedule_insights,
]


def register_inngest(app) -> None:
    inngest.fast_api.serve(app, inngest_client, FUNCTIONS)
    # Inngest calls this endpoint repeatedly from one address and signs its
    # requests, so the per-IP default limit (100/minute) must not apply.
    for route in app.routes:
        if getattr(route, "path", None) == "/api/inngest":
            limiter.exempt(route.endpoint)
