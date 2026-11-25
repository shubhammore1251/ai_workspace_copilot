from __future__ import annotations

import hashlib
import json
import logging
import re
import time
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

# Status IDs from the user's HubSpot Customer Support ticket pipeline (pipeline 0).
# These are provider IDs, not display labels; never send labels such as "NEW".
HUBSPOT_TICKET_PIPELINE_ID = "0"
HUBSPOT_TICKET_STAGE_IDS = {
    "new": "1",
    "in progress": "4609962706",
    "pending": "4609962707",
    "resolved": "4609962708",
    "closed": "4",
}
HUBSPOT_TICKET_VALID_STAGE_IDS = frozenset(HUBSPOT_TICKET_STAGE_IDS.values())


def _normalize_hubspot_ticket_stage_arguments(
    tool_name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """Resolve user-facing ticket stage labels to IDs for the configured pipeline."""
    if tool_name.strip().upper() not in {
        "HUBSPOT_CREATE_TICKET",
        "HUBSPOT_UPDATE_TICKET",
    }:
        return arguments

    normalized = json.loads(json.dumps(arguments, ensure_ascii=False, default=str))

    def normalize_mapping(value: Any, pipeline_id: str) -> None:
        if isinstance(value, dict):
            current_pipeline = str(
                value.get("hs_pipeline", value.get("pipelineId", pipeline_id))
            )
            stage_key = next(
                (key for key in value if str(key).casefold() == "hs_pipeline_stage"),
                None,
            )
            status_key = (
                next(
                    (key for key in value if str(key).casefold() == "status"),
                    None,
                )
                if tool_name.strip().upper() == "HUBSPOT_UPDATE_TICKET"
                else None
            )

            # The model may express a HubSpot ticket stage as `status`, but
            # HubSpot's ticket API property is `hs_pipeline_stage`. Translate
            # only recognized stage labels/IDs and never forward `status`.
            if status_key is not None:
                status_value = value[status_key]
                if status_value is None or not str(status_value).strip():
                    raise ValueError(
                        "HubSpot ticket status must contain a stage label."
                    )
                status = str(status_value).strip()
                status_id = HUBSPOT_TICKET_STAGE_IDS.get(status.casefold())
                if status_id is None and status in HUBSPOT_TICKET_VALID_STAGE_IDS:
                    status_id = status
                if status_id is None:
                    raise ValueError(
                        f"Unsupported HubSpot ticket stage '{status}'. Use one of: "
                        + ", ".join(HUBSPOT_TICKET_STAGE_IDS)
                        + "."
                    )
                if stage_key is not None:
                    existing = value[stage_key]
                    existing_text = (
                        str(existing).strip() if existing is not None else ""
                    )
                    existing_id = HUBSPOT_TICKET_STAGE_IDS.get(existing_text.casefold())
                    if (
                        existing_id is None
                        and existing_text in HUBSPOT_TICKET_VALID_STAGE_IDS
                    ):
                        existing_id = existing_text
                    if existing_id is not None and existing_id != status_id:
                        raise ValueError(
                            "Conflicting HubSpot ticket stage values were supplied."
                        )
                else:
                    stage_key = "hs_pipeline_stage"
                value[stage_key] = status_id
                value.pop(status_key, None)

            if stage_key is not None:
                raw_stage = value[stage_key]
                if raw_stage is not None:
                    stage = str(raw_stage).strip()
                    stage_id = HUBSPOT_TICKET_STAGE_IDS.get(stage.casefold())
                    if stage_id is None and stage in HUBSPOT_TICKET_VALID_STAGE_IDS:
                        stage_id = stage
                    if stage_id is None:
                        raise ValueError(
                            f"Unsupported HubSpot ticket stage '{stage}'. Use one of: "
                            + ", ".join(HUBSPOT_TICKET_STAGE_IDS)
                            + "."
                        )
                    if current_pipeline != HUBSPOT_TICKET_PIPELINE_ID:
                        raise ValueError(
                            "Ticket stage mapping is configured only for HubSpot pipeline 0 (Customer Support)."
                        )
                    value[stage_key] = stage_id
            for child in value.values():
                normalize_mapping(child, current_pipeline)
        elif isinstance(value, list):
            for child in value:
                normalize_mapping(child, pipeline_id)

    normalize_mapping(
        normalized,
        str(
            normalized.get(
                "hs_pipeline", normalized.get("pipelineId", HUBSPOT_TICKET_PIPELINE_ID)
            )
        ),
    )
    return normalized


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
    payload_error = _approval_payload_error(tool_name, arguments)
    if payload_error:
        raise ValueError(payload_error)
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


def revise_pending_action(
    db: Session,
    *,
    user_id: uuid.UUID,
    action_id: uuid.UUID,
    ticket_conversation_id: uuid.UUID | None,
    connection_id: uuid.UUID,
    provider: str,
    tool_name: str,
    arguments: dict[str, Any],
    expected_arguments_sha256: str | None = None,
    replace_arguments: bool = False,
) -> PendingAction:
    """Replace the payload of one still-pending action after ownership checks."""
    action = _owned_action(db, user_id, action_id, lock=True)
    if (
        expected_arguments_sha256 is not None
        and action.arguments_sha256 != expected_arguments_sha256
    ):
        raise ValueError(
            "This approval was changed elsewhere. Refresh it before saving your revision."
        )
    if action.status != "pending_approval":
        raise ValueError(
            f"Only pending approvals can be revised (current status: {action.status})."
        )
    if action.ticket_conversation_id != ticket_conversation_id:
        raise ValueError(
            "The pending action belongs to a different ticket conversation."
        )
    if (
        action.connector_connection_id != connection_id
        or action.provider.casefold() != str(provider).casefold()
        or action.tool_name.casefold() != str(tool_name).casefold()
    ):
        raise ValueError("A revision must use the same connected account and action.")
    if replace_arguments:
        arguments = dict(arguments)
    else:
        merged_arguments = dict(action.arguments or {})
        if str(tool_name).strip().upper() in {
            "SLACK_CHAT_POST_MESSAGE",
            "SLACK_REPLY_TO_MESSAGE",
        }:
            for key in (
                "text",
                "message",
                "content",
                "message_text",
                "markdown_text",
                "message_content",
                "body",
                "content_text",
            ):
                merged_arguments.pop(key, None)
        for key, value in arguments.items():
            if isinstance(value, dict) and isinstance(merged_arguments.get(key), dict):
                merged_arguments[key] = {**merged_arguments[key], **value}
            else:
                merged_arguments[key] = value
        arguments = merged_arguments

    payload_error = _approval_payload_error(tool_name, arguments)
    if payload_error:
        raise ValueError(payload_error)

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

    action.arguments = arguments
    action.arguments_sha256 = _canonical_hash(arguments)
    action.summary = _summary(provider, tool_name, arguments)
    action.expires_at = datetime.now(timezone.utc) + APPROVAL_TTL
    action.error_code = None
    action.error_detail = None
    action.result = None
    action.approved_at = None
    action.denied_at = None
    action.executed_at = None
    action.status = "pending_approval"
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
        db.refresh(action)
        return action
    action.status = "denied"
    action.denied_at = now
    db.commit()
    db.refresh(action)
    return action


def _execute_approved_action_with_safe_retries(
    db: Session,
    connection: ConnectorConnection,
    action: PendingAction,
    arguments: dict[str, Any],
    access: str,
) -> Any:
    """Retry explicit transient provider rejections without risking duplicate writes.

    Structured transient rejections and explicit HTTP 429 responses are safe retry
    signals across providers. Ambiguous transport failures (timeouts, resets, generic
    exceptions) are never retried because the provider may already have accepted a write.
    """
    max_attempts = 3
    transient_markers = (
        "ratelimited",
        "rate_limited",
        "rate limit",
        "too many requests",
        "http 429",
        "status code 429",
        "internal_error",
        "service_unavailable",
        "temporarily_unavailable",
        "server_error",
    )
    last_error: Exception | None = None
    for attempt in range(max_attempts):
        try:
            output = execute_composio_tool_for_connection(
                db, connection, action.tool_name, arguments, expected_access=access
            )
            if isinstance(output, dict) and (
                output.get("successful") is False or output.get("success") is False
            ):
                error_text = str(output.get("error") or output.get("message") or "")
                normalized = error_text.casefold()
                retryable = any(marker in normalized for marker in transient_markers)
                if not retryable or attempt == max_attempts - 1:
                    raise RuntimeError(
                        error_text
                        or "The provider reported that the operation was unsuccessful."
                    )
                retry_after = output.get("retry_after") or output.get("retryAfter")
                try:
                    delay = (
                        min(max(float(retry_after), 0.0), 5.0)
                        if retry_after is not None
                        else (0.5 * (2**attempt))
                    )
                except (TypeError, ValueError):
                    delay = 0.5 * (2**attempt)
                time.sleep(delay)
                continue
            return output
        except Exception as exc:
            last_error = exc
            # Only explicit rate-limit rejections are safe to retry. A timeout,
            # connection reset or generic exception may follow a successful write.
            error_text = str(exc).casefold()
            explicit_rate_limit = any(
                marker in error_text
                for marker in (
                    "ratelimited",
                    "rate_limited",
                    "http 429",
                    "status code 429",
                    "response status 429",
                )
            )
            if not explicit_rate_limit or attempt == max_attempts - 1:
                raise
            match = re.search(r"retry[-_ ]after[:= ]+(\d+(?:\.\d+)?)", error_text)
            delay = min(float(match.group(1)), 5.0) if match else (0.5 * (2**attempt))
            time.sleep(delay)
    if last_error is not None:
        raise last_error
    raise RuntimeError("The connected service operation could not be completed.")


def _meaningful_text(value: Any) -> bool:
    """Return False for blank strings and punctuation/label placeholders."""
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text:
        return False
    normalized = re.sub(r"\s+", " ", text).casefold()
    if normalized in {
        ":",
        ";",
        "-",
        "--",
        "...",
        "…",
        "n/a",
        "none",
        "null",
        "subject:",
        "body:",
        "message:",
        "[subject]",
        "[body]",
    }:
        return False
    return (
        re.fullmatch(r"[\s:;,.!?…\-–—_]+", text) is None
        and re.fullmatch(r"(?:subject|body|message)\s*:\s*", text, re.IGNORECASE)
        is None
    )


def _approval_payload_error(tool_name: str, arguments: Any) -> str | None:
    """Fail closed when a write payload cannot be meaningfully reviewed."""
    args = arguments if isinstance(arguments, dict) else {}

    def present(*keys: str) -> bool:
        for key in keys:
            value = args.get(key)
            if isinstance(value, str) and _meaningful_text(value):
                return True
            if isinstance(value, (dict, list)) and value:
                return True
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return True
        return False

    name = str(tool_name or "").strip().upper()
    if name == "GMAIL_SEND_EMAIL":
        required = (("recipient_email", "to"), ("subject",), ("body", "message"))
        labels = ("recipient", "subject", "body")
        for keys, label in zip(required, labels):
            if not present(*keys):
                return f"Email {label} is missing; no email was sent."
    elif name == "GMAIL_SEND_DRAFT":
        if not present("draft_id"):
            return "Gmail draft ID is missing; no draft was sent."
        if not present("subject") or not present("body", "message"):
            return (
                "The existing Gmail draft content was not included in the approval "
                "payload. Retrieve and preview the draft before sending it."
            )
    elif name in {"SLACK_CHAT_POST_MESSAGE", "SLACK_REPLY_TO_MESSAGE"}:
        if not present("channel", "channel_id"):
            return "Slack channel is missing; no message was posted."
        if not present(
            "text",
            "message",
            "content",
            "message_text",
            "markdown_text",
            "message_content",
            "body",
            "content_text",
        ):
            return "Slack message content is missing; no message was posted."
    elif name == "HUBSPOT_CREATE_NOTE":
        if not present("hs_note_body", "body", "content"):
            return "HubSpot internal note content is missing; no note was created."
    elif name == "HUBSPOT_CREATE_TICKET":
        if not present("properties"):
            return "HubSpot ticket properties are missing; no ticket was created."
    elif name == "HUBSPOT_UPDATE_TICKET":
        if not present("ticket_id", "hs_object_id", "object_id"):
            return "HubSpot ticket identifier is missing; no ticket was updated."
        if not present("properties"):
            return "HubSpot update fields are missing; no ticket was updated."
    return None


def approve_and_execute_pending_action(
    db: Session,
    user_id: uuid.UUID,
    action_id: uuid.UUID,
    expected_arguments_sha256: str | None = None,
) -> PendingAction:
    # Lock and commit the transition before external I/O to prevent duplicate approvals.
    action = _owned_action(db, user_id, action_id, lock=True)
    now = datetime.now(timezone.utc)
    if action.status != "pending_approval":
        raise HTTPException(
            status_code=409,
            detail=f"Action cannot be approved from status '{action.status}'",
        )
    if (
        expected_arguments_sha256 is not None
        and expected_arguments_sha256 != action.arguments_sha256
    ):
        raise HTTPException(
            status_code=409,
            detail="This approval was revised. Refresh the conversation and review the latest payload before approving.",
        )
    if action.expires_at <= now:
        action.status = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="Approval request has expired")
    payload_error = _approval_payload_error(action.tool_name, action.arguments)
    if payload_error:
        action.status = "failed"
        action.error_code = "approval_payload_incomplete"
        action.error_detail = payload_error
        db.commit()
        db.refresh(action)
        return action

    if _canonical_hash(action.arguments) != action.arguments_sha256:
        action.status = "failed"
        action.error_code = "approved_payload_integrity_check_failed"
        db.commit()
        raise HTTPException(
            status_code=409,
            detail="Action payload changed; create a new approval request",
        )
    if action.ticket_conversation_id is not None:
        from app.services.usage_limits import check_tool_execution_slot

        check_tool_execution_slot(db, user_id, action.ticket_conversation_id)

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
        execution_arguments = _normalize_hubspot_ticket_stage_arguments(
            action.tool_name, action.arguments
        )
        output = _execute_approved_action_with_safe_retries(
            db, connection, action, execution_arguments, access
        )
        safe_output = json.loads(json.dumps(output, ensure_ascii=False, default=str))
        if not isinstance(safe_output, dict):
            safe_output = {"value": safe_output}
        action.result = {"output": safe_output}
        action.status = "executed"
        action.executed_at = datetime.now(timezone.utc)
        action.error_code = None
        action.error_detail = None
        if action.ticket_conversation_id is not None:
            from app.services.usage_limits import record_successful_tool_execution

            record_successful_tool_execution(db, user_id, action.ticket_conversation_id)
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
