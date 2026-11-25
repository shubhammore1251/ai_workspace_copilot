from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.usage_limits import UsageLimitConfig, UserAccessGrant, UsageEvent
from app.models.file_record import FileRecord
from app.models.automation_rule import AutomationRule

DEFAULT_LIMITS: dict[str, int] = {
    "workspace_documents": 20,
    "workspace_document_size_mb": 20,
    "ticket_attachments_per_request": 1,
    "conversation_attachments": 6,
    "tickets_per_day": 100,
    "api_ingestion_batch": 25,
    "email_ingestion_per_run": 25,
    "chat_messages_per_conversation": 20,
    "chat_messages_per_day": 100,
    "successful_tool_executions_per_conversation": 4,
    "automation_rules": 5,
}

DAILY_METRICS = {"tickets_per_day", "chat_messages_per_day", "email_tickets_per_day"}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_day_start(now: datetime | None = None) -> datetime:
    current = (now or utc_now()).astimezone(timezone.utc)
    return current.replace(hour=0, minute=0, second=0, microsecond=0)


def get_limit_configuration(db: Session) -> dict[str, int]:
    row = db.get(UsageLimitConfig, 1)
    values = dict(DEFAULT_LIMITS)
    if row and isinstance(row.limits, dict):
        for key, value in row.limits.items():
            if key in DEFAULT_LIMITS and isinstance(value, int) and value >= 0:
                values[key] = value
    return values


def get_user_access(db: Session, user_id: uuid.UUID) -> dict[str, Any]:
    grant = db.scalar(select(UserAccessGrant).where(UserAccessGrant.user_id == user_id))
    return {
        "unlimited_access": bool(grant and grant.unlimited_access),
        "overrides": dict(grant.limit_overrides or {}) if grant else {},
        "note": grant.note if grant else None,
    }


def effective_limits(db: Session, user_id: uuid.UUID) -> tuple[dict[str, int], bool]:
    limits = get_limit_configuration(db)
    access = get_user_access(db, user_id)
    for key, value in access["overrides"].items():
        if key in limits and isinstance(value, int) and value >= 0:
            limits[key] = value
    return limits, access["unlimited_access"]


def _period(metric: str, scope_id: str | None, now: datetime) -> datetime:
    return (
        utc_day_start(now)
        if metric in DAILY_METRICS
        else datetime(1970, 1, 1, tzinfo=timezone.utc)
    )


def current_usage(
    db: Session, user_id: uuid.UUID, metric: str, scope_id: str | None = None
) -> int:
    query = select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
        UsageEvent.user_id == user_id,
        UsageEvent.metric == metric,
    )
    if metric in DAILY_METRICS:
        query = query.where(UsageEvent.created_at >= utc_day_start())
    if scope_id is not None:
        query = query.where(UsageEvent.scope_id == scope_id)
    return int(db.scalar(query) or 0)


def enforce_limit(
    db: Session,
    user_id: uuid.UUID,
    metric: str,
    *,
    scope_id: str | None = None,
    amount: int = 1,
    consume: bool = True,
) -> dict[str, Any]:
    """Serialize per-user quota checks with a PostgreSQL transaction advisory lock."""
    if amount < 1:
        raise ValueError("amount must be positive")
    limits, unlimited = effective_limits(db, user_id)
    if metric not in limits:
        raise ValueError(f"Unknown usage metric: {metric}")
    limit = limits[metric]
    if unlimited:
        return {
            "limit": None,
            "used": current_usage(db, user_id, metric, scope_id),
            "unlimited": True,
        }
    lock_key = f"awc-usage:{user_id}:{metric}:{scope_id or 'global'}:{utc_day_start().date() if metric in DAILY_METRICS else 'lifetime'}"
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": lock_key},
    )
    used = current_usage(db, user_id, metric, scope_id)
    if used + amount > limit:
        reset_at = (
            (utc_day_start() + timedelta(days=1)).isoformat()
            if metric in DAILY_METRICS
            else None
        )
        raise HTTPException(
            status_code=429,
            detail={
                "code": "USAGE_LIMIT_REACHED",
                "metric": metric,
                "message": "You have reached the usage limit for this feature.",
                "used": used,
                "limit": limit,
                "remaining": max(0, limit - used),
                "reset_at": reset_at,
                "timezone": "UTC",
            },
        )
    if consume:
        db.add(
            UsageEvent(
                user_id=user_id, metric=metric, scope_id=scope_id, quantity=amount
            )
        )
        db.flush()
    return {
        "limit": limit,
        "used": used + (amount if consume else 0),
        "unlimited": False,
    }


def record_successful_tool_execution(
    db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    # The operation has already succeeded externally. Record it without a
    # second quota rejection that could misreport a completed provider action.
    lock_key = f"awc-tool-slot:{user_id}:{conversation_id}"
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": lock_key},
    )
    db.add(
        UsageEvent(
            user_id=user_id,
            metric="successful_tool_executions_per_conversation",
            scope_id=str(conversation_id),
            quantity=1,
        )
    )
    db.flush()


def user_usage_summary(db: Session, user_id: uuid.UUID) -> dict[str, Any]:
    limits, unlimited = effective_limits(db, user_id)
    metrics = {
        "tickets_per_day": ("daily", None),
        "chat_messages_per_day": ("daily", None),
        "chat_messages_per_conversation": ("conversation", None),
        "successful_tool_executions_per_conversation": ("conversation", None),
        "workspace_documents": ("workspace", None),
        "conversation_attachments": ("conversation", None),
        "automation_rules": ("workspace", None),
    }
    used = {
        "tickets_per_day": current_usage(db, user_id, "tickets_per_day"),
        "chat_messages_per_day": current_usage(db, user_id, "chat_messages_per_day"),
        "workspace_documents": int(
            db.scalar(
                select(func.count(FileRecord.id)).where(
                    FileRecord.user_id == user_id,
                    FileRecord.conversation_id.is_(None),
                    FileRecord.file_role == "workspace_document",
                    FileRecord.deletion_status == "active",
                )
            )
            or 0
        ),
        "automation_rules": int(
            db.scalar(
                select(func.count(AutomationRule.id)).where(
                    AutomationRule.user_id == user_id
                )
            )
            or 0
        ),
    }
    return {
        "timezone": "UTC",
        "day_resets_at": (utc_day_start() + timedelta(days=1)).isoformat(),
        "unlimited_access": unlimited,
        "limits": limits,
        "usage": used,
    }


def check_tool_execution_slot(
    db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    """Count successful tools plus in-flight attempts; failed attempts are free."""
    from app.models.ticket_chat_execution import TicketChatExecution

    limits, unlimited = effective_limits(db, user_id)
    if unlimited:
        return
    lock_key = f"awc-tool-slot:{user_id}:{conversation_id}"
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": lock_key},
    )
    successful = current_usage(
        db, user_id, "successful_tool_executions_per_conversation", str(conversation_id)
    )
    pending = int(
        db.scalar(
            select(func.count(TicketChatExecution.id)).where(
                TicketChatExecution.user_id == user_id,
                TicketChatExecution.conversation_id == conversation_id,
                TicketChatExecution.selected_action_name.is_not(None),
                TicketChatExecution.status.in_(["queued", "running"]),
            )
        )
        or 0
    )
    limit = limits["successful_tool_executions_per_conversation"]
    if successful + pending >= limit:
        raise HTTPException(
            429,
            detail={
                "code": "USAGE_LIMIT_REACHED",
                "metric": "successful_tool_executions_per_conversation",
                "message": "This conversation has reached its successful tool-execution allowance.",
                "used": successful,
                "pending": pending,
                "limit": limit,
                "remaining": max(0, limit - successful - pending),
                "timezone": "UTC",
            },
        )
