from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.inngest_client import TICKET_RESOLUTION_EVENT, send_job
from app.models.support_ticket import SupportTicket
from app.models.ticket_workflow_run import TicketWorkflowRun

logger = logging.getLogger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def initial_stages(ticket: SupportTicket) -> list[dict]:
    received_at = ticket.created_at.isoformat() if ticket.created_at else _now()
    return [
        {
            "key": "ticket_received",
            "label": "Ticket received",
            "status": "completed",
            "started_at": received_at,
            "completed_at": received_at,
            "description": f"Received via {ticket.source} intake.",
        },
        {
            "key": "triage",
            "label": "Triage",
            "status": "completed",
            "started_at": received_at,
            "completed_at": received_at,
            "description": f"Category {ticket.category or 'unclassified'}, priority {ticket.priority}.",
        },
        {
            "key": "knowledge_retrieval",
            "label": "Knowledge retrieval",
            "status": "pending",
            "started_at": None,
            "completed_at": None,
            "description": "Waiting for resolution workflow.",
        },
        {
            "key": "draft_generation",
            "label": "Draft generation",
            "status": "pending",
            "started_at": None,
            "completed_at": None,
            "description": "Waiting for resolution workflow.",
        },
        {
            "key": "human_review",
            "label": "Human review",
            "status": "pending",
            "started_at": None,
            "completed_at": None,
            "description": "Waiting for draft generation.",
        },
        {
            "key": "outcome_recorded",
            "label": "Outcome recorded",
            "status": "pending",
            "started_at": None,
            "completed_at": None,
            "description": "Will be recorded after review.",
        },
    ]


def update_stage(
    run: TicketWorkflowRun, key: str, status: str, description: str | None = None
) -> None:
    now = _now()
    stages = [dict(stage) for stage in (run.stages or [])]
    for stage in stages:
        if stage.get("key") == key:
            if status in {"running", "awaiting_review"} and not stage.get("started_at"):
                stage["started_at"] = now
            if status in {"completed", "failed", "awaiting_review", "skipped"}:
                stage.setdefault("started_at", now)
                stage["completed_at"] = now if status != "awaiting_review" else None
            stage["status"] = status
            if description is not None:
                stage["description"] = description
            break
    run.stages = stages


def start_ticket_workflow(db: Session, ticket: SupportTicket) -> TicketWorkflowRun:
    existing = db.scalar(
        select(TicketWorkflowRun)
        .where(
            TicketWorkflowRun.ticket_id == ticket.id,
            TicketWorkflowRun.status.in_(
                ["queued", "running", "awaiting_review", "completed"]
            ),
        )
        .order_by(TicketWorkflowRun.created_at.desc())
    )
    if existing is not None:
        return existing

    run = TicketWorkflowRun(
        user_id=ticket.user_id,
        ticket_id=ticket.id,
        status="queued",
        stages=initial_stages(ticket),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        send_job(
            TICKET_RESOLUTION_EVENT,
            ticket_id=str(ticket.id),
            user_id=str(ticket.user_id),
            workflow_run_id=str(run.id),
        )
    except Exception as exc:
        db.rollback()
        failed = db.get(TicketWorkflowRun, run.id)
        if failed is not None:
            failed.status = "failed"
            failed.error_message = (
                "Background worker is unavailable; resolution can be retried."
            )
            update_stage(failed, "draft_generation", "failed", failed.error_message)
            update_stage(
                failed, "outcome_recorded", "failed", "Resolution could not be queued."
            )
            db.commit()
        logger.exception("Could not enqueue ticket resolution for ticket %s", ticket.id)
        return failed or run
    return run


def latest_workflow_run(db: Session, ticket_id) -> TicketWorkflowRun | None:
    return db.scalar(
        select(TicketWorkflowRun)
        .where(TicketWorkflowRun.ticket_id == ticket_id)
        .order_by(TicketWorkflowRun.created_at.desc())
    )


def record_review_outcome(db: Session, ticket: SupportTicket, decision: str) -> None:
    run = latest_workflow_run(db, ticket.id)
    if run is None:
        return
    if decision == "edit":
        update_stage(
            run,
            "human_review",
            "awaiting_review",
            "Draft edited; awaiting reviewer decision.",
        )
        run.status = "awaiting_review"
    else:
        update_stage(
            run, "human_review", "completed", f"Reviewer decision: {decision}."
        )
        update_stage(run, "outcome_recorded", "completed", f"Outcome: {decision}.")
        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
    db.add(run)
