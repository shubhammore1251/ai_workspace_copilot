import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.support_ticket import SupportTicket
from app.models.ticket_workflow_run import TicketWorkflowRun
from app.models.user import User

router = APIRouter(prefix="/automations", tags=["Automations"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/runs")
def list_workflow_runs(
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_filter: str | None = Query(None, alias="status", max_length=30),
):
    query = (
        select(TicketWorkflowRun, SupportTicket)
        .join(SupportTicket, SupportTicket.id == TicketWorkflowRun.ticket_id)
        .where(TicketWorkflowRun.user_id == user.id, SupportTicket.user_id == user.id)
    )
    if status_filter:
        query = query.where(TicketWorkflowRun.status == status_filter)
    rows = db.execute(
        query.order_by(TicketWorkflowRun.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return {
        "items": [
            {
                "id": str(run.id),
                "ticket_id": str(ticket.id),
                "ticket_subject": ticket.subject,
                "ticket_status": ticket.status,
                "source": ticket.source,
                "priority": ticket.priority,
                "category": ticket.category,
                "status": run.status,
                "stages": run.stages or [],
                "error_message": run.error_message,
                "started_at": run.started_at,
                "completed_at": run.completed_at,
                "created_at": run.created_at,
                "updated_at": run.updated_at,
            }
            for run, ticket in rows
        ],
        "total": db.scalar(
            select(func.count()).select_from(TicketWorkflowRun)
            .where(
                TicketWorkflowRun.user_id == user.id,
                *([TicketWorkflowRun.status == status_filter] if status_filter else []),
            )
        ) or 0,
        "limit": limit,
        "offset": offset,
    }


@router.get("/runs/{run_id}")
def get_workflow_run(run_id: uuid.UUID, db: DbSession, user: CurrentUser):
    row = db.execute(
        select(TicketWorkflowRun, SupportTicket)
        .join(SupportTicket, SupportTicket.id == TicketWorkflowRun.ticket_id)
        .where(TicketWorkflowRun.id == run_id, TicketWorkflowRun.user_id == user.id, SupportTicket.user_id == user.id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    run, ticket = row
    return {
        "id": str(run.id),
        "ticket_id": str(ticket.id),
        "ticket_subject": ticket.subject,
        "ticket_status": ticket.status,
        "source": ticket.source,
        "priority": ticket.priority,
        "category": ticket.category,
        "status": run.status,
        "stages": run.stages or [],
        "error_message": run.error_message,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "created_at": run.created_at,
        "updated_at": run.updated_at,
    }
