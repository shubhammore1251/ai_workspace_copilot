import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models.user import User
from app.models.support_ticket import SupportTicket
from app.schemas.tickets import TicketCreate, TicketResponse, TicketListResponse
from app.services.ticket_ingestion import (
    classify_ticket,
    detect_duplicate,
    customer_history,
)
from app.services.resolution_service import build_resolution_context
from app.workers.tasks import resolve_support_ticket

router = APIRouter(prefix="/tickets", tags=["Support Tickets"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_ticket(payload: TicketCreate, db: DbSession, user: CurrentUser):
    duplicate = detect_duplicate(
        db,
        user.id,
        str(payload.customer_email) if payload.customer_email else None,
        payload.subject,
        payload.body,
    )
    triage = classify_ticket(payload.subject, payload.body)
    ticket = SupportTicket(
        user_id=user.id,
        customer_email=str(payload.customer_email) if payload.customer_email else None,
        subject=payload.subject.strip(),
        body=payload.body.strip(),
        source=payload.source,
        status="possible_duplicate" if duplicate else "triaged",
        category=triage["category"],
        priority=triage["priority"],
        triage={
            **triage,
            "customer_history": customer_history(
                db,
                user.id,
                str(payload.customer_email) if payload.customer_email else None,
            ),
            "duplicate_confidence": "high" if duplicate else None,
        },
    )
    if duplicate:
        ticket.duplicate_of = duplicate.id
    db.add(ticket)
    db.flush()
    ticket.resolution = build_resolution_context(
        ticket, ticket.triage["customer_history"], triage
    )
    db.commit()
    db.refresh(ticket)
    from app.services.ticket_workflow_service import start_ticket_workflow

    start_ticket_workflow(db, ticket)
    db.refresh(ticket)
    return ticket


@router.get("", response_model=TicketListResponse)
def list_tickets(
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_filter: str | None = Query(None, alias="status", max_length=30),
    priority: str | None = Query(None, max_length=20),
    category: str | None = Query(None, max_length=50),
    source: str | None = Query(None, max_length=30),
    search: str | None = Query(None, min_length=1, max_length=200),
):
    """List the authenticated user's tickets with inbox-friendly filters."""
    filters = [SupportTicket.user_id == user.id]
    if status_filter:
        filters.append(SupportTicket.status == status_filter)
    if priority:
        filters.append(SupportTicket.priority == priority)
    if category:
        filters.append(SupportTicket.category == category)
    if source:
        filters.append(SupportTicket.source == source)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                SupportTicket.subject.ilike(pattern),
                SupportTicket.body.ilike(pattern),
                SupportTicket.customer_email.ilike(pattern),
            )
        )

    stmt = select(SupportTicket).where(*filters)
    count_stmt = select(func.count()).select_from(SupportTicket).where(*filters)
    total = db.scalar(count_stmt) or 0
    items = db.scalars(
        stmt.order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return {"items": items, "total": total}


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(ticket_id: uuid.UUID, db: DbSession, user: CurrentUser):
    ticket = db.scalar(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id, SupportTicket.user_id == user.id
        )
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.post(
    "/{ticket_id}/resolve",
    response_model=TicketResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_csrf)],
)
def generate_ticket_resolution(
    ticket_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    tool_query: str | None = Query(None, max_length=2000),
):
    """Generate a human-reviewable support response draft; never send it."""
    ticket = db.scalar(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id, SupportTicket.user_id == user.id
        )
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if ticket.status in {"possible_duplicate", "escalated", "resolved"}:
        raise HTTPException(
            409, "This ticket is not eligible for automatic draft generation"
        )
    ticket.resolution = {
        **(ticket.resolution or {}),
        "execution_status": "queued",
        "execution_error": None,
        "safety_note": "Draft generation runs in the background. No customer-facing message is sent.",
    }
    db.commit()
    db.refresh(ticket)
    try:
        resolve_support_ticket.apply_async(
            args=[str(ticket.id), str(user.id), tool_query],
            task_id=f"ticket-{ticket.id}",
        )
    except Exception as exc:
        db.rollback()
        ticket = db.scalar(
            select(SupportTicket).where(
                SupportTicket.id == ticket_id, SupportTicket.user_id == user.id
            )
        )
        if ticket is not None:
            ticket.resolution = {
                **(ticket.resolution or {}),
                "execution_status": "failed",
                "execution_error": "Background worker is unavailable. Please retry.",
            }
            db.commit()
        raise HTTPException(503, "Background worker is unavailable") from exc
    return ticket


@router.post(
    "/{ticket_id}/review",
    response_model=TicketResponse,
    dependencies=[Depends(require_csrf)],
)
def review_ticket(
    ticket_id: uuid.UUID,
    decision: str,
    db: DbSession,
    user: CurrentUser,
    draft_response: str | None = Query(None, min_length=1, max_length=6000),
):
    if decision not in {"approve", "edit", "reject", "escalate", "resolve"}:
        raise HTTPException(status_code=422, detail="Unsupported review decision")
    ticket = db.scalar(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id, SupportTicket.user_id == user.id
        )
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    current_resolution = ticket.resolution or {}
    if (
        decision == "approve"
        and not str(current_resolution.get("draft_response") or "").strip()
    ):
        raise HTTPException(
            409, detail="Generate a resolution draft before approving it"
        )
    if decision == "edit" and not (draft_response and draft_response.strip()):
        raise HTTPException(422, detail="draft_response is required when decision=edit")

    ticket.resolution = {
        **current_resolution,
        **(
            {"draft_response": draft_response.strip(), "draft_status": "human_edited"}
            if decision == "edit" and draft_response
            else {}
        ),
        "review_status": {
            "approve": "approved_for_manual_send",
            "edit": "needs_edit",
            "reject": "rejected",
            "escalate": "escalated",
            "resolve": "marked_resolved",
        }[decision],
        "review_decision": decision,
    }
    if decision == "escalate":
        ticket.status = "escalated"
    elif decision == "resolve":
        ticket.status = "resolved"
    elif decision == "approve":
        # Approval records permission for a human to send; it never sends here.
        ticket.status = "approved_for_manual_send"
    elif decision == "edit":
        ticket.status = "awaiting_review"
    elif decision == "reject":
        ticket.status = "open"
    db.commit()
    from app.services.ticket_workflow_service import record_review_outcome

    record_review_outcome(db, ticket, decision)
    db.commit()
    db.refresh(ticket)
    return ticket
