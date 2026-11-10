from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.cache import get_json, set_json
from app.core.config import settings
from app.db.session import get_db
from app.models.agent_execution import AgentExecution
from app.models.support_ticket import SupportTicket
from app.models.ticket_chat_execution import TicketChatExecution
from app.models.ticket_workflow_run import TicketWorkflowRun
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]

OPEN_STATUSES = (
    "open",
    "new",
    "triaged",
    "drafted",
    "awaiting_review",
    "waiting_for_customer",
)
REVIEW_STATUSES = ("awaiting_review", "drafted")
CACHE_TTL_SECONDS = 300


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _percent_change(current: int, previous: int) -> float | None:
    if previous == 0:
        return 100.0 if current else 0.0
    return round(((current - previous) / previous) * 100, 1)


def _build_summary(db: Session, user_id: Any, now: datetime) -> dict:
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_start = today_start - timedelta(days=1)
    previous_day_start = yesterday_start - timedelta(days=1)
    week_start = today_start - timedelta(days=6)
    owned = SupportTicket.user_id == user_id

    def count_between(
        start: datetime, end: datetime, *, status: str | None = None, timestamp=None
    ) -> int:
        column = timestamp if timestamp is not None else SupportTicket.created_at
        conditions = [owned, column >= start, column < end]
        if status:
            conditions.append(SupportTicket.status == status)
        return int(
            db.scalar(
                select(func.count()).select_from(SupportTicket).where(*conditions)
            )
            or 0
        )

    total_tickets = int(
        db.scalar(select(func.count()).select_from(SupportTicket).where(owned)) or 0
    )
    open_tickets = int(
        db.scalar(
            select(func.count())
            .select_from(SupportTicket)
            .where(owned, SupportTicket.status.in_(OPEN_STATUSES))
        )
        or 0
    )
    pending_review = int(
        db.scalar(
            select(func.count())
            .select_from(SupportTicket)
            .where(owned, SupportTicket.status.in_(REVIEW_STATUSES))
        )
        or 0
    )
    resolved_today = count_between(
        today_start,
        now + timedelta(microseconds=1),
        status="resolved",
        timestamp=SupportTicket.resolved_at,
    )
    resolved_yesterday = count_between(
        yesterday_start,
        today_start,
        status="resolved",
        timestamp=SupportTicket.resolved_at,
    )
    resolved_previous_day = count_between(
        previous_day_start,
        yesterday_start,
        status="resolved",
        timestamp=SupportTicket.resolved_at,
    )

    volume_rows = db.execute(
        select(func.date(SupportTicket.created_at), func.count())
        .where(
            owned,
            SupportTicket.created_at >= week_start,
            SupportTicket.created_at < now + timedelta(microseconds=1),
        )
        .group_by(func.date(SupportTicket.created_at))
    ).all()
    resolved_rows = db.execute(
        select(func.date(SupportTicket.resolved_at), func.count())
        .where(
            owned,
            SupportTicket.resolved_at >= week_start,
            SupportTicket.resolved_at < now + timedelta(microseconds=1),
        )
        .group_by(func.date(SupportTicket.resolved_at))
    ).all()
    incoming_by_day = {str(day): int(count) for day, count in volume_rows}
    resolved_by_day = {str(day): int(count) for day, count in resolved_rows}
    ticket_volume = []
    for offset in range(7):
        day = (week_start + timedelta(days=offset)).date().isoformat()
        ticket_volume.append(
            {
                "date": day,
                "incoming": incoming_by_day.get(day, 0),
                "resolved": resolved_by_day.get(day, 0),
            }
        )

    category_rows = db.execute(
        select(SupportTicket.category, func.count())
        .where(owned, SupportTicket.status.in_(OPEN_STATUSES))
        .group_by(SupportTicket.category)
        .order_by(func.count().desc())
        .limit(8)
    ).all()
    categories = [
        {"category": category or "Uncategorized", "count": int(count)}
        for category, count in category_rows
    ]

    return {
        "generated_at": now.isoformat(),
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "tickets": {
            "total": total_tickets,
            "open": open_tickets,
            "pending_review": pending_review,
            "resolved_today": resolved_today,
            "resolved_change_pct": _percent_change(resolved_today, resolved_yesterday),
            "resolved_yesterday": resolved_yesterday,
            "resolved_previous_day": resolved_previous_day,
        },
        "ticket_volume_last_7_days": ticket_volume,
        "tickets_by_category": categories,
        "metric_notes": [
            "Counts are scoped to the authenticated user.",
            "Average draft time is unavailable because draft start and completion timestamps are not recorded reliably.",
            "Customer satisfaction is unavailable because no feedback records are currently stored.",
        ],
    }


@router.get("/summary")
def get_dashboard_summary(db: DbSession, user: CurrentUser) -> dict:
    """Return cached deterministic dashboard analytics; PostgreSQL is the source of truth."""
    cache_key = f"dashboard:summary:{user.id}:v1"
    cached = get_json(cache_key)
    if cached is not None:
        return {**cached, "cache": {"hit": True, "ttl_seconds": CACHE_TTL_SECONDS}}

    now = datetime.now(timezone.utc)
    summary = _build_summary(db, user.id, now)
    set_json(cache_key, summary, ttl_seconds=CACHE_TTL_SECONDS)
    return {**summary, "cache": {"hit": False, "ttl_seconds": CACHE_TTL_SECONDS}}


@router.get("/recent-tickets")
def get_recent_tickets(db: DbSession, user: CurrentUser, limit: int = 6) -> dict:
    """Return recent ticket rows live; intentionally not cached."""
    safe_limit = max(1, min(limit, 20))
    tickets = db.scalars(
        select(SupportTicket)
        .where(SupportTicket.user_id == user.id)
        .order_by(SupportTicket.updated_at.desc(), SupportTicket.id.desc())
        .limit(safe_limit)
    ).all()
    return {
        "items": [
            {
                "id": str(ticket.id),
                "subject": ticket.subject,
                "customer_email": ticket.customer_email,
                "status": ticket.status,
                "priority": ticket.priority,
                "category": ticket.category,
                "source": ticket.source,
                "created_at": _iso(ticket.created_at),
                "updated_at": _iso(ticket.updated_at),
            }
            for ticket in tickets
        ],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/ai-activity")
def get_ai_activity(db: DbSession, user: CurrentUser, limit: int = 6) -> dict:
    """Return actual workflow and agent execution records live; no synthetic events."""
    safe_limit = max(1, min(limit, 20))
    workflow_rows = db.execute(
        select(
            TicketWorkflowRun,
            SupportTicket.subject,
            SupportTicket.category,
            SupportTicket.priority,
        )
        .join(SupportTicket, SupportTicket.id == TicketWorkflowRun.ticket_id)
        .where(TicketWorkflowRun.user_id == user.id, SupportTicket.user_id == user.id)
        .order_by(TicketWorkflowRun.updated_at.desc())
        .limit(safe_limit)
    ).all()
    chat_rows = db.scalars(
        select(TicketChatExecution)
        .where(TicketChatExecution.user_id == user.id)
        .order_by(TicketChatExecution.created_at.desc())
        .limit(safe_limit)
    ).all()
    agent_rows = db.scalars(
        select(AgentExecution)
        .where(AgentExecution.user_id == user.id)
        .order_by(AgentExecution.updated_at.desc())
        .limit(safe_limit)
    ).all()

    events: list[dict[str, Any]] = []
    for run, subject, category, priority in workflow_rows:
        status = run.status
        title = {
            "completed": "Ticket processing completed",
            "failed": "Ticket processing failed",
            "running": "Ticket processing in progress",
            "awaiting_review": "Draft ready for review",
            "queued": "Ticket processing queued",
        }.get(status, "Ticket workflow updated")
        events.append(
            {
                "id": f"workflow:{run.id}",
                "title": title,
                "detail": subject or "Support ticket",
                "status": status,
                "category": category,
                "priority": priority,
                "occurred_at": _iso(run.updated_at or run.created_at),
                "kind": "ticket_workflow",
            }
        )
    for execution in chat_rows:
        events.append(
            {
                "id": f"ticket-chat:{execution.id}",
                "title": "Ticket assistant activity",
                "detail": f"Assistant execution {execution.status.replace('_', ' ')}",
                "status": execution.status,
                "occurred_at": _iso(
                    execution.completed_at
                    or execution.started_at
                    or execution.created_at
                ),
                "kind": "ticket_assistant",
            }
        )
    for execution in agent_rows:
        events.append(
            {
                "id": f"agent:{execution.id}",
                "title": "AI agent execution",
                "detail": f"Agent execution {execution.status.replace('_', ' ')}",
                "status": execution.status,
                "occurred_at": _iso(execution.updated_at or execution.created_at),
                "kind": "agent_execution",
            }
        )

    events.sort(key=lambda item: item["occurred_at"] or "", reverse=True)
    return {
        "items": events[:safe_limit],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
