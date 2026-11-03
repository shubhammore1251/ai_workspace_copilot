import uuid
from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models.user import User
from app.models.support_ticket import SupportTicket
from app.models.ticket_workflow_run import TicketWorkflowRun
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
        category=(payload.category.strip() if payload.category else triage["category"]),
        priority=(payload.priority or triage["priority"]),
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
    from app.services.automation_service import dispatch_ticket_event_safely
    dispatch_ticket_event_safely(db, ticket, "ticket_created")
    if str(ticket.priority).lower() == "urgent":
        dispatch_ticket_event_safely(db, ticket, "ticket_urgent")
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
        search_conditions = [
            SupportTicket.subject.ilike(pattern),
            SupportTicket.body.ilike(pattern),
            SupportTicket.customer_email.ilike(pattern),
        ]
        try:
            search_conditions.append(SupportTicket.id == uuid.UUID(search.strip()))
        except ValueError:
            pass
        filters.append(or_(*search_conditions))

    stmt = select(SupportTicket).where(*filters)
    count_stmt = select(func.count()).select_from(SupportTicket).where(*filters)
    total = db.scalar(count_stmt) or 0
    items = db.scalars(
        stmt.order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return {"items": items, "total": total}


@router.get("/summary")
def get_ticket_summary(db: DbSession, user: CurrentUser) -> dict:
    """Return authenticated-user ticket counts for shared workspace UI state."""
    rows = db.execute(
        select(SupportTicket.status, func.count())
        .where(SupportTicket.user_id == user.id)
        .group_by(SupportTicket.status)
    ).all()
    by_status = {str(ticket_status): int(count) for ticket_status, count in rows}

    open_statuses = {
        "open",
        "new",
        "triaged",
        "drafted",
        "waiting_for_customer",
        "possible_duplicate",
        "auto_reply_pending",
    }
    review_statuses = {"awaiting_review", "approved_for_manual_send"}

    total = sum(by_status.values())
    open_count = sum(by_status.get(value, 0) for value in open_statuses)
    awaiting_review = sum(
        by_status.get(value, 0) for value in review_statuses
    )
    escalated = by_status.get("escalated", 0)

    return {
        "total": total,
        "open": open_count,
        "awaiting_review": awaiting_review,
        "escalated": escalated,
        "inbox_badge": open_count + awaiting_review + escalated,
        "by_status": by_status,
    }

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

    # A repeated approval after confirmed delivery must be a true no-op.
    # Do not overwrite the final ticket status or review audit fields.
    if decision == "approve" and current_resolution.get("email_send_status") == "sent":
        db.refresh(ticket)
        return ticket

    if decision == "approve" and current_resolution.get("email_send_status") in {
        "sending",
        "unknown",
    }:
        raise HTTPException(
            status_code=409,
            detail=(
                "The email is already being sent or its delivery outcome is uncertain. "
                "Check the support mailbox before taking another action."
            ),
        )

    if (
        decision == "approve"
        and not str(current_resolution.get("draft_response") or "").strip()
    ):
        raise HTTPException(
            409, detail="Generate a resolution draft before approving it"
        )
    if decision == "edit" and not (draft_response and draft_response.strip()):
        raise HTTPException(422, detail="draft_response is required when decision=edit")

    previous_draft = str(current_resolution.get("draft_response") or "").strip()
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
    insights = (ticket.resolution or {}).get("resolution_insights")
    if isinstance(insights, dict):
        insights = {**insights}
        draft_insights = dict(insights.get("draft") or {})
        analytics_insights = dict(insights.get("analytics") or {})
        draft_insights["review_status"] = ticket.resolution.get("review_status", "pending_human_review")
        draft_insights["human_review_required"] = decision not in {"approve", "resolve"}
        analytics_insights["resolution_outcome"] = ticket.resolution.get("review_status", "pending_human_review")
        insights["draft"] = draft_insights
        insights["analytics"] = analytics_insights
        ticket.resolution = {**ticket.resolution, "resolution_insights": insights}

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
        # Rejection starts a fresh draft-generation run. Preserve the rejected
        # draft in the resolution record for traceability.
        rejected_drafts = list(current_resolution.get("rejected_drafts") or [])
        if previous_draft:
            rejected_drafts.append(
                {
                    "draft_response": previous_draft,
                    "rejected_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        ticket.resolution = {
            **ticket.resolution,
            "rejected_drafts": rejected_drafts[-10:],
            "draft_response": None,
            "draft_status": "regeneration_queued",
            "execution_status": "queued",
            "execution_error": None,
            "review_status": "pending_human_review",
            "review_decision": "reject",
            "safety_note": "The previous draft was rejected. A replacement draft is being generated; no customer-facing message is sent.",
        }
        ticket.status = "open"

    db.commit()
    from app.services.ticket_workflow_service import (
        initial_stages,
        record_review_outcome,
    )

    record_review_outcome(db, ticket, decision)
    db.commit()

    if decision == "reject":
        # Keep the previous completed workflow run as the audit record and
        # create a new run so the worker does not short-circuit on that run.
        run = TicketWorkflowRun(
            user_id=ticket.user_id,
            ticket_id=ticket.id,
            status="queued",
            stages=initial_stages(ticket),
        )
        db.add(run)
        db.commit()
        try:
            resolve_support_ticket.apply_async(
                args=[str(ticket.id), str(user.id), None],
                task_id=f"ticket-regeneration-{run.id}",
            )
        except Exception as exc:
            run.status = "failed"
            run.error_message = (
                "Background worker is unavailable; regenerate the draft manually."
            )
            ticket.resolution = {
                **(ticket.resolution or {}),
                "execution_status": "failed",
                "execution_error": "Background worker is unavailable. Please retry draft generation.",
            }
            db.commit()
            raise HTTPException(
                503,
                "Background worker is unavailable; draft regeneration could not be queued.",
            ) from exc

    if decision == "approve":
        from app.services.ticket_email_service import (
            TicketEmailSendError,
            send_ticket_reply,
        )

        try:
            ticket = send_ticket_reply(
                db,
                ticket_id=ticket.id,
                user_id=user.id,
                automatic=False,
            )
        except TicketEmailSendError as exc:
            # Approval is durable, but it is not delivery confirmation.
            # The email service commits failed/unknown delivery state before
            # raising, so return an error without rolling back that state.
            raise HTTPException(
                status_code=502,
                detail=str(exc),
            ) from exc
        except (LookupError, PermissionError, ValueError) as exc:
            raise HTTPException(409, str(exc)) from exc

    if decision in {"escalate", "resolve"}:
        from app.services.automation_service import dispatch_ticket_event_safely
        dispatch_ticket_event_safely(db, ticket, "ticket_escalated" if decision == "escalate" else "ticket_resolved")
    db.refresh(ticket)
    return ticket


@router.post(
    "/{ticket_id}/send",
    response_model=TicketResponse,
    dependencies=[Depends(require_csrf)],
)
def send_ticket_response(
    ticket_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
):
    """Send the explicitly approved response through the original support mailbox."""
    from app.services.ticket_email_service import (
        TicketEmailSendError,
        send_ticket_reply,
    )

    try:
        return send_ticket_reply(
            db,
            ticket_id=ticket_id,
            user_id=user.id,
            automatic=False,
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except TicketEmailSendError as exc:
        raise HTTPException(502, str(exc)) from exc
