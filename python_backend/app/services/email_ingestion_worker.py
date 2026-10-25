"""Batch-oriented Composio Gmail ingestion. Run periodically with the worker CLI.

The action slug and query arguments are configurable because Composio action schemas
vary by provider/toolkit version. No mailbox is polled unless it is explicitly marked
as a support_inbound connection.
"""

from __future__ import annotations
import logging
import uuid
from typing import Any
from datetime import datetime, timezone
from email.utils import parseaddr
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.connector_connection import ConnectorConnection
from app.services.composio_client import get_composio_client
from app.services.external_ticket_ingestion import persist_external_ticket

logger = logging.getLogger(__name__)
DEFAULT_BATCH_SIZE = 25
MAX_BATCH_SIZE = 100


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", None) or getattr(tool, "slug", None) or "")


def _tool_parameters(tool: Any) -> set[str]:
    schema = getattr(tool, "args_schema", None)
    if schema is not None:
        fields = getattr(schema, "model_fields", None) or getattr(
            schema, "__fields__", None
        )
        if fields:
            return set(fields.keys())
    raw = (
        getattr(tool, "input_parameters", None)
        or getattr(tool, "parameters", None)
        or {}
    )
    if isinstance(raw, dict):
        return set((raw.get("properties") or {}).keys())
    return set()


def _normalize_messages(result: Any) -> tuple[list[dict[str, Any]], str | None]:
    if isinstance(result, dict):
        token = (
            result.get("nextPageToken")
            or result.get("next_page_token")
            or result.get("next_page")
        )
        for key in ("messages", "data", "results", "items"):
            value = result.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)], str(
                    token
                ) if token else None
        if isinstance(result.get("message"), dict):
            return [result["message"]], str(token) if token else None
    if isinstance(result, list):
        return [item for item in result if isinstance(item, dict)], None
    return [], None


def _first(message: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = message.get(key)
        if value is not None and not isinstance(value, (dict, list)):
            text = str(value).strip()
            if text:
                return text
    return ""


def _find_search_tool(db: Session, user_id: uuid.UUID, connection: ConnectorConnection):
    """Discover an appropriate read action from the connected Gmail account.

    Action names and schemas are supplied by Composio at runtime. We deliberately
    avoid requiring an action slug or JSON argument blob in application settings.
    """
    client = get_composio_client()
    try:
        tools = client.tools.get(
            connection.composio_user_id,
            toolkits=[connection.toolkit_slug or "gmail"],
            connected_account_ids=[connection.connected_account_id],
            limit=100,
        )
    except TypeError as exc:
        raise RuntimeError(
            "Installed Composio SDK must support connected-account-scoped tool discovery"
        ) from exc

    candidates = []
    for tool in tools:
        name = _tool_name(tool).lower()
        if "gmail" not in name and "email" not in name and "message" not in name:
            continue
        if not any(
            term in name
            for term in (
                "fetch_emails",
                "list_messages",
                "search_messages",
                "get_messages",
                "messages_list",
                "messages_search",
                "search_emails",
                "list_emails",
            )
        ):
            continue
        parameters = _tool_parameters(tool)
        # Prefer actions that support bounded results and ideally pagination.
        score = int(
            bool(parameters & {"max_results", "maxResults", "limit", "page_size"})
        )
        score += int(
            bool(parameters & {"page_token", "pageToken", "nextPageToken", "page"})
        )
        score += int(bool(parameters & {"query", "q", "search_query"}))
        candidates.append((score, tool))

    if not candidates:
        raise RuntimeError(
            "No suitable Gmail read/list/search action is available for this connected account. "
            "Check its Composio permissions and available Gmail actions."
        )
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def _fetch_batch(
    db: Session,
    connection: ConnectorConnection,
    batch_size: int,
    *,
    page_token: str | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    tool = _find_search_tool(db, connection.user_id, connection)
    parameters = _tool_parameters(tool)
    arguments: dict[str, Any] = {}

    # These are application-owned defaults. Only pass arguments supported by the
    # discovered action schema; the connected account is scoped during discovery.
    for key in ("user_id", "userId"):
        if key in parameters:
            arguments[key] = "me"
    for key in ("query", "q", "search_query"):
        if key in parameters:
            arguments[key] = "in:inbox"
            break
    for key in ("max_results", "maxResults", "limit", "page_size", "pageSize"):
        if key in parameters:
            arguments[key] = batch_size
            break
    if page_token:
        for key in ("page_token", "pageToken", "nextPageToken"):
            if key in parameters:
                arguments[key] = page_token
                break

    invoke = getattr(tool, "invoke", None)
    if not callable(invoke):
        raise RuntimeError("Discovered Composio Gmail action does not support invoke()")
    result = invoke(arguments)
    return _normalize_messages(result)


def poll_support_mailboxes(
    db: Session,
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_batches_per_connection: int = 4,
) -> dict[str, int]:
    if batch_size < 1 or batch_size > MAX_BATCH_SIZE:
        raise ValueError(f"batch_size must be between 1 and {MAX_BATCH_SIZE}")
    connections = db.scalars(
        select(ConnectorConnection)
        .where(
            ConnectorConnection.provider == "gmail",
            ConnectorConnection.purpose == "support_inbound",
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
        )
        .order_by(ConnectorConnection.created_at.asc())
    ).all()
    totals = {
        "connections": len(connections),
        "fetched": 0,
        "created": 0,
        "skipped": 0,
        "duplicates": 0,
        "errors": 0,
    }
    for connection in connections:
        try:
            page_token = connection.email_page_token
            exhausted = False
            for _ in range(max_batches_per_connection):
                # Prefer a provider cursor when supported; otherwise only one bounded batch is safe.
                messages, next_page_token = _fetch_batch(
                    db, connection, batch_size, page_token=page_token
                )
                if not messages:
                    exhausted = True
                    page_token = None
                    break
                totals["fetched"] += len(messages)
                processed = 0
                for message in messages[:batch_size]:
                    message_id = _first(
                        message, "id", "message_id", "messageId", "threadId"
                    )
                    subject = _first(message, "subject", "Subject")
                    body = _first(
                        message, "text", "body", "textBody", "snippet", "plain_text"
                    )
                    sender_raw = _first(
                        message, "from", "sender", "from_email", "email"
                    )
                    _, sender = parseaddr(sender_raw)
                    sender = sender or sender_raw
                    if not message_id or not subject or not body:
                        totals["skipped"] += 1
                        continue
                    outcome, _, _ = persist_external_ticket(
                        db,
                        user_id=connection.user_id,
                        source="email",
                        external_id=f"{connection.connected_account_id}:{message_id}",
                        customer_email=sender or None,
                        subject=subject,
                        body=body,
                        event_source="composio_gmail",
                    )
                    totals[
                        outcome
                        if outcome in {"created", "skipped", "duplicate"}
                        else "errors"
                    ] += 1
                    processed += 1
                # Advance only when the provider returns a real pagination token.
                if (
                    not next_page_token
                    or next_page_token == page_token
                    or processed == 0
                ):
                    if len(messages) < batch_size:
                        exhausted = True
                        page_token = None
                    elif not next_page_token:
                        totals["errors"] += 1
                        logger.error(
                            "Gmail action returned a full batch without a pagination token; refusing to advance the sync checkpoint for connection %s",
                            connection.id,
                        )
                    break
                page_token = next_page_token
                connection.email_page_token = page_token
                db.commit()
            connection.email_page_token = page_token
            if exhausted:
                connection.last_email_sync_at = datetime.now(timezone.utc)
            db.commit()
        except Exception:
            db.rollback()
            totals["errors"] += 1
            logger.exception("Email polling failed for connection %s", connection.id)
    return totals
