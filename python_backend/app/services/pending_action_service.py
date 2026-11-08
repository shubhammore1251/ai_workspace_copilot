from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.connector_connection import ConnectorConnection
from app.models.integration_catalog import IntegrationCatalog, IntegrationActionCatalog
from app.models.pending_action import PendingAction
from app.models.conversation import Message
from app.services.composio_tool_service import execute_composio_tool_for_connection
from app.tools.registry import (
    classify_tool_name,
    provider_for_tool_name,
    catalog_action,
)

logger = logging.getLogger(__name__)

APPROVAL_TTL = timedelta(minutes=15)


def _canonical_hash(arguments: dict[str, Any]) -> str:
    encoded = json.dumps(
        arguments,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _summary(provider: str, tool_name: str, arguments: dict[str, Any]) -> str:
    # Never rely on model-generated summaries for what the approval authorizes.
    details = []
    for key in (
        "to",
        "recipient",
        "email",
        "subject",
        "title",
        "name",
        "channel",
        "file_name",
        "spreadsheet_id",
        "calendar_id",
    ):
        value = arguments.get(key)
        if isinstance(value, (str, int, float)) and str(value).strip():
            details.append(f"{key.replace('_', ' ')}: {str(value)[:120]}")
    return (
        f"{provider} · {tool_name}" + (" — " + "; ".join(details) if details else "")
    )[:500]


def create_pending_action(
    db: Session,
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID | None,
    connection_id: uuid.UUID,
    provider: str,
    tool_name: str,
    operation_type: str,
    arguments: dict[str, Any],
    ticket_conversation_id: uuid.UUID | None = None,
    ticket_origin_message_id: uuid.UUID | None = None,
) -> PendingAction:
    if operation_type not in {"write", "destructive", "permission"}:
        raise ValueError("Only external mutations can require approval.")
    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == connection_id,
            ConnectorConnection.user_id == user_id,
            ConnectorConnection.provider == provider,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
        )
    )
    if connection is None:
        raise ValueError("The connected account is no longer available.")
    integration = db.get(IntegrationCatalog, provider)
    action_entry = db.get(
        IntegrationActionCatalog, str(tool_name or "").strip().upper()
    )
    if (
        integration is None
        or integration.status != "active"
        or not integration.is_enabled
        or not integration.is_implemented
        or action_entry is None
        or not action_entry.is_enabled
    ):
        raise ValueError(
            "The integration or action is unavailable in the central catalog."
        )
    origin_message_id = None
    if conversation_id is not None:
        origin_message_id = db.scalar(
            select(Message.id)
            .where(Message.conversation_id == conversation_id, Message.role == "user")
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
    action = PendingAction(
        user_id=user_id,
        origin_message_id=origin_message_id,
        conversation_id=conversation_id,
        ticket_conversation_id=ticket_conversation_id,
        ticket_origin_message_id=ticket_origin_message_id,
        connector_connection_id=connection_id,
        provider=provider,
        tool_name=tool_name,
        operation_type=operation_type,
        summary=_summary(provider, tool_name, arguments),
        arguments=arguments,
        arguments_sha256=_canonical_hash(arguments),
        status="pending_approval",
        expires_at=datetime.now(timezone.utc) + APPROVAL_TTL,
    )
    db.add(action)
    db.commit()
    db.refresh(action)
    return action


def list_pending_actions(
    db: Session,
    user_id: uuid.UUID,
    *,
    status_filter: str | None = None,
    limit: int = 50,
    ticket_conversation_id: uuid.UUID | None = None,
) -> list[PendingAction]:
    query = select(PendingAction).where(PendingAction.user_id == user_id)
    if ticket_conversation_id is not None:
        query = query.where(
            PendingAction.ticket_conversation_id == ticket_conversation_id
        )
    if status_filter:
        query = query.where(PendingAction.status == status_filter)
    return list(
        db.scalars(query.order_by(PendingAction.requested_at.desc()).limit(limit)).all()
    )


def _owned_action(
    db: Session, user_id: uuid.UUID, action_id: uuid.UUID, *, lock: bool = False
) -> PendingAction:
    query = select(PendingAction).where(
        PendingAction.id == action_id, PendingAction.user_id == user_id
    )
    if lock:
        query = query.with_for_update()
    action = db.scalar(query)
    if action is None:
        raise HTTPException(status_code=404, detail="Pending action not found")
    return action


def deny_pending_action(
    db: Session, user_id: uuid.UUID, action_id: uuid.UUID
) -> PendingAction:
    action = _owned_action(db, user_id, action_id, lock=True)
    now = datetime.now(timezone.utc)
    if action.status != "pending_approval":
        raise HTTPException(
            status_code=409,
            detail=f"Action cannot be denied from status '{action.status}'",
        )
    if action.expires_at <= now:
        action.status = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="Approval request has expired")
    action.status = "denied"
    action.denied_at = now
    db.commit()
    db.refresh(action)
    return action


def approve_and_execute_pending_action(
    db: Session, user_id: uuid.UUID, action_id: uuid.UUID
) -> PendingAction:
    # Lock and commit the transition before external I/O to prevent duplicate approvals.
    action = _owned_action(db, user_id, action_id, lock=True)
    now = datetime.now(timezone.utc)
    if action.status != "pending_approval":
        raise HTTPException(
            status_code=409,
            detail=f"Action cannot be approved from status '{action.status}'",
        )
    if action.expires_at <= now:
        action.status = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="Approval request has expired")
    if _canonical_hash(action.arguments) != action.arguments_sha256:
        action.status = "failed"
        action.error_code = "approved_payload_integrity_check_failed"
        db.commit()
        raise HTTPException(
            status_code=409,
            detail="Action payload changed; create a new approval request",
        )
    action.approved_at = now
    action.status = "executing"
    db.commit()
    db.refresh(action)

    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == action.connector_connection_id,
            ConnectorConnection.user_id == user_id,
            ConnectorConnection.provider == action.provider,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
        )
    )
    if connection is None:
        action.status = "failed"
        action.error_code = "connected_account_unavailable"
        action.error_detail = (
            "The connected account was disconnected before approval execution."
        )
        db.commit()
        db.refresh(action)
        return action

    integration = db.get(IntegrationCatalog, action.provider)
    action_entry = db.get(IntegrationActionCatalog, action.tool_name.strip().upper())
    actual_provider = provider_for_tool_name(action.tool_name)
    access = classify_tool_name(action.tool_name, action.provider)
    if (
        integration is None
        or integration.status != "active"
        or not integration.is_enabled
        or not integration.is_implemented
        or action_entry is None
        or not action_entry.is_enabled
        or actual_provider != action.provider
        or access not in {"write"}
        or catalog_action(action.tool_name, action.provider) is None
    ):
        action.status = "failed"
        action.error_code = "tool_policy_denied"
        action.error_detail = "The tool no longer satisfies the mutation policy."
        db.commit()
        db.refresh(action)
        return action

    try:
        output = execute_composio_tool_for_connection(
            db, connection, action.tool_name, action.arguments, expected_access=access
        )
        if isinstance(output, dict) and (
            output.get("successful") is False or output.get("success") is False
        ):
            raise RuntimeError(
                str(
                    output.get("error")
                    or output.get("message")
                    or "The provider reported that the operation was unsuccessful."
                )
            )
        safe_output = json.loads(json.dumps(output, ensure_ascii=False, default=str))
        if not isinstance(safe_output, dict):
            safe_output = {"value": safe_output}
        action.result = {"output": safe_output}
        action.status = "executed"
        action.executed_at = datetime.now(timezone.utc)
        action.error_code = None
        action.error_detail = None
    except Exception as exc:
        logger.exception(
            "Approved action execution failed action_id=%s tool=%s",
            action.id,
            action.tool_name,
        )
        action.status = "failed"
        action.error_code = "external_tool_execution_failed"
        action.error_detail = str(exc)[:2000]
    db.commit()
    db.refresh(action)
    return action
