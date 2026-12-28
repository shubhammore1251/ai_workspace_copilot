from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from app.services.ticket_thread_service import add_message
from app.services.composio_client import get_tools
from app.services.safe_http import resolve_public_addresses, safe_json_post

from app.models.connector_connection import ConnectorConnection
from app.models.support_ticket import SupportTicket
from app.models.support_mailbox import SupportMailbox
from app.services.composio_client import get_composio_client
from app.services.customer_response_formatter import format_customer_response

logger = logging.getLogger(__name__)


class TicketEmailSendError(RuntimeError):
    pass


def _schema_fields(tool: Any) -> set[str]:
    schema = getattr(tool, "args_schema", None)
    fields = getattr(schema, "model_fields", None) if schema is not None else None
    if fields is None and schema is not None:
        fields = getattr(schema, "__fields__", None)
    if fields:
        return set(fields)
    raw = (
        getattr(tool, "input_parameters", None)
        or getattr(tool, "parameters", None)
        or {}
    )
    return set((raw.get("properties") or {}).keys()) if isinstance(raw, dict) else set()


def _result_mapping(result: Any) -> dict[str, Any] | None:
    """Normalize Composio SDK response objects without assuming a dict response."""
    if isinstance(result, dict):
        return result
    for method_name in ("model_dump", "dict"):
        method = getattr(result, method_name, None)
        if callable(method):
            try:
                value = method()
            except Exception:
                continue
            if isinstance(value, dict):
                return value
    if result is not None and hasattr(result, "successful"):
        return {
            "successful": getattr(result, "successful", None),
            "data": getattr(result, "data", None),
            "error": getattr(result, "error", None),
        }
    return None


def _send_gmail_thread_reply(
    connection: ConnectorConnection,
    *,
    recipient: str,
    body: str,
    thread_id: str,
) -> dict[str, Any]:
    client = get_composio_client()
    tools = get_tools(
        client,
        connection.composio_user_id,
        toolkits=[connection.toolkit_slug or "gmail"],
        limit=100,
    )
    tool = next(
        (
            item
            for item in tools
            if str(getattr(item, "name", None) or getattr(item, "slug", "")).upper()
            == "GMAIL_REPLY_TO_THREAD"
        ),
        None,
    )
    if tool is None:
        raise TicketEmailSendError(
            "Gmail reply action is unavailable. Reconnect the support mailbox with send permission."
        )

    fields = _schema_fields(tool)
    required = {"recipient_email", "message_body", "thread_id"}
    if not required.issubset(fields):
        raise TicketEmailSendError(
            "The connected Gmail reply action does not expose the required thread-reply fields."
        )

    arguments: dict[str, Any] = {
        "recipient_email": recipient,
        "message_body": body,
        "thread_id": thread_id,
    }
    if "user_id" in fields:
        arguments["user_id"] = "me"

    tool_slug = str(
        getattr(tool, "slug", None)
        or getattr(tool, "name", None)
        or "GMAIL_REPLY_TO_THREAD"
    )
    # Match the positional tool identifier used by the shared Composio service.
    result = client.tools.execute(
        tool_slug,
        user_id=connection.composio_user_id,
        connected_account_id=connection.connected_account_id,
        arguments=arguments,
        dangerously_skip_version_check=True,
    )
    normalized = _result_mapping(result)
    if normalized is None:
        raise TicketEmailSendError(
            "Gmail returned an unrecognized response. Send status requires reconciliation."
        )
    if normalized.get("successful") is False:
        error = normalized.get("error")
        if isinstance(error, dict):
            error = error.get("message") or error.get("detail") or str(error)
        raise ValueError(str(error or "Gmail rejected the message."))
    if normalized.get("successful") is not True:
        raise TicketEmailSendError(
            "Gmail did not confirm whether the message was sent. Check the mailbox before retrying."
        )
    return normalized


def _find_thread_id(value: Any) -> str | None:
    if isinstance(value, dict):
        for key in ("threadId", "thread_id"):
            if value.get(key):
                return str(value[key])
        for nested in value.values():
            if found := _find_thread_id(nested):
                return found
    return None


def _support_inbox(db: Session, user_id: uuid.UUID):
    """The connected support inbox replies are sent from, with its settings."""
    connections = db.scalars(
        select(ConnectorConnection).where(
            ConnectorConnection.user_id == user_id,
            ConnectorConnection.provider == "gmail",
            ConnectorConnection.purpose == "support_inbound",
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
        )
    ).all()
    for connection in connections:
        mailbox = (
            db.get(SupportMailbox, connection.support_mailbox_id)
            if connection.support_mailbox_id
            else None
        )
        if mailbox is not None and mailbox.is_enabled:
            return connection, mailbox
    raise ValueError("Connect a support inbox in Connections to reply to form tickets.")


def _send_new_gmail(
    connection: ConnectorConnection, *, recipient: str, subject: str, body: str
) -> dict[str, Any]:
    client = get_composio_client()
    result = _result_mapping(
        client.tools.execute(
            "GMAIL_SEND_EMAIL",
            user_id=connection.composio_user_id,
            connected_account_id=connection.connected_account_id,
            arguments={
                "recipient_email": recipient,
                "subject": subject,
                "body": body,
            },
            dangerously_skip_version_check=True,
        )
    )
    if result is None or result.get("successful") is None:
        raise TicketEmailSendError(
            "Gmail did not confirm whether the message was sent."
        )
    if result["successful"] is False:
        raise ValueError(str(result.get("error") or "Gmail rejected the message."))
    return result


def _validate_callback_target(callback_url: str) -> None:
    """Reject callback URLs that do not resolve exclusively to public IPs."""
    from urllib.parse import urlsplit

    parsed = urlsplit(callback_url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValueError("The configured callback URL is invalid.")
    if parsed.port not in (None, 443):
        raise ValueError("The callback URL must use the default HTTPS port.")
    resolve_public_addresses(parsed.hostname, 443)


def _send_api_callback(
    callback_url: str, payload: dict[str, Any], ticket_id: uuid.UUID
) -> dict[str, Any]:
    _validate_callback_target(callback_url)
    try:
        response = safe_json_post(
            callback_url,
            payload,
            headers={
                "Idempotency-Key": str(ticket_id),
                "X-AWC-Event": "ticket.reply",
            },
            timeout=10.0,
        )
    except (TimeoutError, OSError) as exc:
        raise TicketEmailSendError(
            "Callback delivery failed or timed out; its outcome is uncertain."
        ) from exc
    if 500 <= response.status:
        raise TicketEmailSendError(
            f"Callback endpoint returned HTTP {response.status}; delivery outcome may be uncertain."
        )
    if not 200 <= response.status < 300:
        raise ValueError(
            f"Callback endpoint rejected the reply with HTTP {response.status}."
        )
    return {"status_code": response.status}


def send_ticket_reply(
    db: Session,
    *,
    ticket_id: uuid.UUID,
    user_id: uuid.UUID,
    automatic: bool = False,
) -> SupportTicket:
    """Send one approved/safe reply through the exact Gmail support mailbox.

    The database state is committed before the external side effect. If the
    provider outcome is ambiguous, the ticket is marked unknown and is not
    automatically retryable, preventing duplicate customer emails.
    """
    ticket = db.scalar(
        select(SupportTicket)
        .where(SupportTicket.id == ticket_id, SupportTicket.user_id == user_id)
        .with_for_update()
    )
    if ticket is None:
        raise LookupError("Ticket not found.")

    resolution = dict(ticket.resolution or {})
    triage = dict(ticket.triage or {})

    # source_metadata is canonical. Fall back to triage.email_delivery
    # for tickets ingested before the source_metadata column existed.
    delivery = dict(ticket.source_metadata or triage.get("email_delivery") or {})

    send_status = str(resolution.get("email_send_status") or "not_sent")

    if send_status == "sent":
        return ticket
    if send_status in {"sending", "unknown"}:
        raise TicketEmailSendError(
            "A send is already in progress or its outcome is uncertain. Check the support mailbox before retrying."
        )
    if send_status == "failed" and resolution.get("email_send_retryable") is not True:
        raise TicketEmailSendError(
            "This send cannot be retried automatically because delivery may have occurred."
        )

    if automatic:
        if ticket.status in {"escalated", "possible_duplicate", "resolved"}:
            raise PermissionError(
                "Automatic replies are paused for escalated, duplicate, or resolved tickets."
            )
        if resolution.get("auto_send_eligible") is not True:
            raise PermissionError(
                "This ticket has not passed the automatic-send safety gate."
            )
        if resolution.get("requires_human_review") is not False:
            raise PermissionError("This ticket requires human review.")
    else:
        if ticket.status != "approved_for_manual_send":
            raise PermissionError("Approve this ticket for manual sending first.")
        if resolution.get("review_status") != "approved_for_manual_send":
            raise PermissionError("A recorded manual approval is required.")

    recipient = str(ticket.customer_email or "").strip()
    draft = str(resolution.get("draft_response") or "").strip()
    if draft:
        # Normalize at the final delivery boundary as well as during generation.
        # This preserves the greeting/signature for legacy drafts and edited replies.
        draft = format_customer_response(draft)
    callback_url = str(delivery.get("callback_url") or "").strip()
    ticket_source = str(getattr(ticket, "source", "email") or "").lower()
    is_api_ticket = ticket_source in {"webhook", "api"}

    # A form ticket's first reply starts the thread; later ones continue it.
    starts_thread = ticket_source == "web_form" and not delivery.get("thread_id")
    if not is_api_ticket and ticket_source not in {"email", "web_form"}:
        raise ValueError(
            f"No supported reply delivery route is configured for ticket source '{ticket_source or 'unknown'}'."
        )

    if not draft:
        raise ValueError("A response draft is required.")
    if is_api_ticket:
        if not callback_url:
            raise ValueError(
                "This API-originated ticket has no callback URL configured."
            )
        _validate_callback_target(callback_url)
        connection = None
        mailbox = None
        thread_id = None
    elif starts_thread:
        if not recipient:
            raise ValueError("The customer email is required.")
        connection, mailbox = _support_inbox(db, user_id)
        thread_id = None
    else:
        thread_id = str(delivery.get("thread_id") or "").strip()
        connection_id = delivery.get("connector_connection_id")
        if not recipient or not thread_id or not connection_id:
            raise ValueError(
                "The original Gmail thread and support mailbox are required, along with the customer email."
            )
        try:
            connection_uuid = uuid.UUID(str(connection_id))
        except ValueError as exc:
            raise ValueError(
                "The original support mailbox reference is invalid."
            ) from exc

        connection = db.scalar(
            select(ConnectorConnection).where(
                ConnectorConnection.id == connection_uuid,
                ConnectorConnection.user_id == user_id,
                ConnectorConnection.provider == "gmail",
                ConnectorConnection.purpose == "support_inbound",
                ConnectorConnection.status == "connected",
                ConnectorConnection.connected_account_id
                == delivery.get("connected_account_id"),
            )
        )
        if connection is None:
            raise ValueError("The original support mailbox is no longer connected.")

        mailbox = (
            db.get(SupportMailbox, connection.support_mailbox_id)
            if connection.support_mailbox_id
            else None
        )
        if (
            mailbox is None
            or mailbox.user_id != user_id
            or not mailbox.is_enabled
            or str(delivery.get("support_email") or "").lower()
            != mailbox.support_email.lower()
        ):
            raise ValueError(
                "The original support mailbox configuration is unavailable or has changed."
            )

    # Freeze this exact draft and reserve the send before calling Gmail.
    resolution.update(
        {
            "email_send_status": "sending",
            "email_send_attempted_at": datetime.now(timezone.utc).isoformat(),
            "email_send_retryable": False,
            "email_send_mode": "automatic" if automatic else "manual_approved",
            "email_send_error": None,
        }
    )
    ticket.resolution = resolution
    db.commit()
    db.refresh(ticket)

    try:
        if is_api_ticket:
            result = _send_api_callback(
                callback_url,
                {
                    "external_ticket_id": delivery.get("external_ticket_id"),
                    "ticket_id": str(ticket.id),
                    "customer_email": recipient or None,
                    "subject": ticket.subject,
                    "response": draft,
                    "status": "answered",
                },
                ticket.id,
            )
        elif starts_thread:
            result = _send_new_gmail(
                connection,
                recipient=recipient,
                subject=ticket.subject,
                body=draft,
            )
        else:
            result = _send_gmail_thread_reply(
                connection,
                recipient=recipient,
                body=draft,
                thread_id=thread_id,
            )
    except ValueError as exc:
        # A provider-declared rejection is a definitive failure and can be retried.
        db.refresh(ticket)
        ticket.resolution = {
            **(ticket.resolution or {}),
            "email_send_status": "failed",
            "email_send_retryable": True,
            "email_send_error": str(exc)[:1000],
        }
        db.commit()
        raise TicketEmailSendError(str(exc)) from exc
    except Exception as exc:
        logger.exception("Reply delivery outcome is uncertain for ticket %s", ticket.id)
        db.refresh(ticket)
        ticket.resolution = {
            **(ticket.resolution or {}),
            "email_send_status": "unknown",
            "email_send_retryable": False,
            "email_send_error": (
                "The delivery outcome could not be confirmed. Check the destination system before taking further action."
            ),
        }
        db.commit()
        raise TicketEmailSendError(
            "The send outcome is uncertain. Check the destination system before retrying."
        ) from exc

    db.refresh(ticket)
    ticket.resolution = {
        **(ticket.resolution or {}),
        "email_send_status": "sent",
        "email_sent_at": datetime.now(timezone.utc).isoformat(),
        "email_send_retryable": False,
        "email_send_error": None,
        "email_provider_message_id": (
            ((result.get("data") or {}).get("message_id"))
            if isinstance(result.get("data"), dict)
            else None
        ),
    }
    ticket.status = "awaiting_customer"
    if starts_thread:
        if new_thread := _find_thread_id(result):
            ticket.source_metadata = {
                **(ticket.source_metadata or {}),
                "provider": "gmail",
                "thread_id": new_thread,
                "connector_connection_id": str(connection.id),
                "connected_account_id": str(connection.connected_account_id),
                "support_mailbox_id": str(mailbox.id),
                "support_email": mailbox.support_email,
            }
        else:
            logger.warning(
                "No thread ID returned; replies will open new tickets: %s", ticket.id
            )
    add_message(ticket, "agent", draft)
    db.commit()
    db.refresh(ticket)
    return ticket
