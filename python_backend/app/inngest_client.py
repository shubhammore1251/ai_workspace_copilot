"""Inngest client, event names and the single helper used to enqueue jobs.

Kept separate from the function definitions so that services and tasks can
send events without import cycles.
"""

from typing import Any

import inngest
import logging

from app.core.config import settings

logger = logging.getLogger("app.inngest")

inngest_client = inngest.Inngest(
    app_id="ai-workspace-copilot",
    logger=logger,
    is_production=settings.environment.strip().lower() in {"production", "prod"},
)

TICKET_CHAT_EVENT = "ticket/chat.execution.requested"
TICKET_ACTION_EVENT = "ticket/action.execution.requested"
TICKET_RESOLUTION_EVENT = "ticket/resolution.requested"
AUTOMATION_EVENT = "automation/execution.requested"
DOCUMENT_INGEST_EVENT = "document/ingest.requested"
INSIGHTS_REFRESH_EVENT = "insights/refresh.requested"


def send_job(name: str, **data: Any) -> None:
    """Enqueue one background job. Raises if Inngest cannot accept the event.

    Synchronous on purpose: call it from ``def`` routes, services and jobs,
    never directly from an ``async def`` handler.
    """
    inngest_client.send_sync(inngest.Event(name=name, data=data))
