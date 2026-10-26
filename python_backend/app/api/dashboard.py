from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.support_ticket import SupportTicket
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]

OPEN_STATUSES = ("open", "new", "triaged", "drafted", "awaiting_review", "waiting_for_customer")


@router.get("/summary")
def get_dashboard_summary(db: DbSession, user: CurrentUser) -> dict:
    """Return dashboard metrics derived from persisted tickets for this user.

    Response-time averages and auto-resolution rates are intentionally omitted:
    the current schema does not record reliable first-response/resolution timestamps
    or an automated-resolution outcome.
    """
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=6)
    owned = SupportTicket.user_id == user.id

    total_tickets = db.scalar(
        select(func.count()).select_from(SupportTicket).where(owned)
    ) or 0
    open_tickets = db.scalar(
        select(func.count()).select_from(SupportTicket).where(
            owned, SupportTicket.status.in_(OPEN_STATUSES)
        )
    ) or 0
    pending_review = db.scalar(
        select(func.count()).select_from(SupportTicket).where(
            owned,
            SupportTicket.status.in_(("awaiting_review", "drafted")),
        )
    ) or 0
    resolved_today = db.scalar(
        select(func.count()).select_from(SupportTicket).where(
            owned,
            SupportTicket.status == "resolved",
            SupportTicket.updated_at >= today_start,
        )
    ) or 0

    volume_rows = db.execute(
        select(
            func.date(SupportTicket.created_at).label("day"),
            func.count().label("incoming"),
        )
        .where(owned, SupportTicket.created_at >= week_start)
        .group_by(func.date(SupportTicket.created_at))
        .order_by(func.date(SupportTicket.created_at))
    ).all()
    volume_by_day = {str(day): int(count) for day, count in volume_rows}
    ticket_volume = []
    for day_offset in range(7):
        day = (week_start + timedelta(days=day_offset)).date().isoformat()
        ticket_volume.append({"date": day, "incoming": volume_by_day.get(day, 0)})

    category_rows = db.execute(
        select(SupportTicket.category, func.count())
        .where(owned)
        .group_by(SupportTicket.category)
        .order_by(func.count().desc())
        .limit(8)
    ).all()
    categories = [
        {"category": category or "uncategorized", "count": int(count)}
        for category, count in category_rows
    ]

    recent_tickets = db.scalars(
        select(SupportTicket)
        .where(owned)
        .order_by(SupportTicket.updated_at.desc(), SupportTicket.id.desc())
        .limit(8)
    ).all()
    recent_activity = [
        {
            "ticket_id": str(ticket.id),
            "subject": ticket.subject,
            "customer_email": ticket.customer_email,
            "status": ticket.status,
            "priority": ticket.priority,
            "category": ticket.category,
            "source": ticket.source,
            "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
        }
        for ticket in recent_tickets
    ]

    return {
        "generated_at": now.isoformat(),
        "tickets": {
            "total": int(total_tickets),
            "open": int(open_tickets),
            "pending_review": int(pending_review),
            "resolved_today": int(resolved_today),
        },
        "ticket_volume_last_7_days": ticket_volume,
        "tickets_by_category": categories,
        "recent_activity": recent_activity,
        "metric_notes": [
            "Counts are scoped to the authenticated user.",
            "Average response time and auto-resolution rate are not reported because reliable source timestamps/outcomes are not currently stored.",
        ],
    }
