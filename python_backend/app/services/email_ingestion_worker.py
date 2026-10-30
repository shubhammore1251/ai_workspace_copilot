
"""Batch-oriented Composio Gmail ingestion.

Run periodically with the worker CLI or Celery Beat.

Only explicitly configured support_inbound Gmail connections are polled.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from email.utils import parseaddr
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.connector_connection import ConnectorConnection
from app.models.support_mailbox import SupportMailbox
from app.services.composio_client import get_composio_client
from app.services.external_ticket_ingestion import persist_external_ticket


logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 15
MAX_BATCH_SIZE = 20
GMAIL_FETCH_ACTION = "GMAIL_FETCH_EMAILS"


def _tool_name(tool: Any) -> str:
    return str(
        getattr(tool, "name", None)
        or getattr(tool, "slug", None)
        or ""
    )


def _tool_parameters(tool: Any) -> set[str]:
    schema = getattr(tool, "args_schema", None)

    if schema is not None:
        fields = getattr(schema, "model_fields", None)
        if fields is None:
            fields = getattr(schema, "__fields__", None)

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


def _normalize_messages(
    result: Any,
) -> tuple[list[dict[str, Any]], str | None]:
    """Normalize the Composio ToolExecutionResponse dictionary."""

    if not isinstance(result, dict):
        return [], None

    if result.get("successful") is False:
        raise RuntimeError(
            f"Composio Gmail execution failed: {result.get('error')}"
        )

    data = result.get("data")

    if isinstance(data, dict):
        messages = data.get("messages")

        token = (
            data.get("nextPageToken")
            or data.get("next_page_token")
            or data.get("next_page")
        )

        if isinstance(messages, list):
            return (
                [item for item in messages if isinstance(item, dict)],
                str(token) if token else None,
            )

    # Fallback for alternative Composio response shapes.
    token = (
        result.get("nextPageToken")
        or result.get("next_page_token")
        or result.get("next_page")
    )

    for key in ("messages", "results", "items"):
        value = result.get(key)

        if isinstance(value, list):
            return (
                [item for item in value if isinstance(item, dict)],
                str(token) if token else None,
            )

    if isinstance(result.get("message"), dict):
        return [result["message"]], str(token) if token else None

    return [], str(token) if token else None


def _first(message: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = message.get(key)

        if value is not None and not isinstance(value, (dict, list)):
            text = str(value).strip()
            if text:
                return text

    return ""


def _find_search_tool(
    db: Session,
    user_id: uuid.UUID,
    connection: ConnectorConnection,
) -> tuple[str, set[str]]:
    """Discover Gmail fetch action and return its execution slug and schema."""

    client = get_composio_client()

    tools = client.tools.get(
        connection.composio_user_id,
        toolkits=[connection.toolkit_slug or "gmail"],
        limit=100,
    )

    for tool in tools:
        if _tool_name(tool).upper() == GMAIL_FETCH_ACTION:
            return GMAIL_FETCH_ACTION, _tool_parameters(tool)

    raise RuntimeError(
        f"Required Composio Gmail action {GMAIL_FETCH_ACTION} "
        "was not found. Check the connected account's Gmail permissions."
    )


def _fetch_batch(
    db: Session,
    connection: ConnectorConnection,
    batch_size: int,
    *,
    page_token: str | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch one bounded page from the explicitly connected Gmail account."""

    client = get_composio_client()

    tool_slug, parameters = _find_search_tool(
        db,
        connection.user_id,
        connection,
    )

    arguments: dict[str, Any] = {}

    if "user_id" in parameters:
        arguments["user_id"] = "me"
    elif "userId" in parameters:
        arguments["userId"] = "me"

    # Restrict polling to unread inbox messages.
    query = "in:inbox is:unread newer_than:30d"

    # if not page_token and connection.last_email_sync_at:
    #     synced_at = connection.last_email_sync_at

    #     if synced_at.tzinfo is None:
    #         synced_at = synced_at.replace(tzinfo=timezone.utc)

    #     query = (
    #         "in:inbox is:unread "
    #         f"after:{max(0, int(synced_at.timestamp()) - 2)}"
    #     )

    mailbox = getattr(connection, "support_mailbox", None)
    keywords = list(getattr(mailbox, "subject_keywords", None) or [])

    if keywords:
        safe_keywords = [
            re.sub(r"[^A-Za-z0-9@._ -]", " ", str(term)).strip()
            for term in keywords
        ]
        safe_keywords = [term for term in safe_keywords if term]

        if safe_keywords:
            subject_terms = " ".join(
                f'subject:"{term}"' for term in safe_keywords
            )
            query += f" {{{subject_terms}}}"

    query_key = next(
        (key for key in ("query", "q", "search_query") if key in parameters),
        None,
    )

    if query_key is None:
        raise RuntimeError(
            "GMAIL_FETCH_EMAILS does not expose a supported query parameter. "
            "Refusing to fetch emails without unread/subject filtering."
        )

    arguments[query_key] = query

    for key in (
        "max_results",
        "maxResults",
        "limit",
        "page_size",
        "pageSize",
    ):
        if key in parameters:
            arguments[key] = batch_size
            break
    else:
        raise RuntimeError(
            "GMAIL_FETCH_EMAILS does not support bounded result pagination."
        )

    if page_token:
        for key in ("page_token", "pageToken", "nextPageToken"):
            if key in parameters:
                arguments[key] = page_token
                break

    if "include_payload" in parameters:
        arguments["include_payload"] = True

    # Account isolation is enforced at execution time.
    result = client.tools.execute(
        slug=tool_slug,
        user_id=connection.composio_user_id,
        connected_account_id=connection.connected_account_id,
        arguments=arguments,
        dangerously_skip_version_check=True,
    )

    return _normalize_messages(result)


def poll_support_mailboxes(
    db: Session,
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_batches_per_connection: int = 4,
) -> dict[str, int]:
    """Poll enabled support mailboxes and ingest emails as external tickets."""

    if batch_size < 10 or batch_size > MAX_BATCH_SIZE:
        raise ValueError(
            f"batch_size must be between 10 and {MAX_BATCH_SIZE}"
        )

    connections = db.scalars(
        select(ConnectorConnection)
        .join(
            SupportMailbox,
            ConnectorConnection.support_mailbox_id == SupportMailbox.id,
        )
        .where(
            ConnectorConnection.provider == "gmail",
            ConnectorConnection.purpose == "support_inbound",
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
            SupportMailbox.is_enabled.is_(True),
        )
        .order_by(ConnectorConnection.created_at.asc())
    ).all()

    for connection in connections:
        mailbox_id = getattr(connection, "support_mailbox_id", None)

        if mailbox_id is not None:
            connection.support_mailbox = db.get(SupportMailbox, mailbox_id)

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

            configured_batch_size = int(
                getattr(
                    getattr(connection, "support_mailbox", None),
                    "batch_size",
                    DEFAULT_BATCH_SIZE,
                )
            )

            effective_batch_size = min(
                MAX_BATCH_SIZE,
                max(10, configured_batch_size),
                batch_size,
            )

            # Process one bounded page per polling cycle.
            messages, next_page_token = _fetch_batch(
                db,
                connection,
                effective_batch_size,
                page_token=page_token,
            )

            if not messages:
                if next_page_token and next_page_token != page_token:
                    connection.email_page_token = next_page_token
                else:
                    connection.email_page_token = None
                    connection.last_email_sync_at = datetime.now(timezone.utc)

                db.commit()
                continue

            messages = messages[:effective_batch_size]
            totals["fetched"] += len(messages)
            page_had_errors = False

            for message in messages:
                message_id = _first(
                    message,
                    "messageId",
                    "message_id",
                    "id",
                )

                subject = _first(
                    message,
                    "subject",
                    "Subject",
                )

                body = _first(
                    message,
                    "messageText",
                    "text",
                    "body",
                    "textBody",
                    "snippet",
                    "plain_text",
                )

                sender_raw = _first(
                    message,
                    "sender",
                    "from",
                    "from_email",
                    "email",
                )

                _, sender = parseaddr(sender_raw)
                sender = sender or sender_raw

                if not message_id or not subject or not body:
                    totals["skipped"] += 1
                    logger.warning(
                        "Skipping malformed Gmail message for connection %s",
                        connection.id,
                    )
                    continue

                try:
                    outcome, ticket, reason = persist_external_ticket(
                        db,
                        user_id=connection.user_id,
                        source="email",
                        external_id=f"{connection.connected_account_id}:{message_id}",
                        customer_email=sender or None,
                        subject=subject,
                        body=body,
                        event_source="composio_gmail",
                        subject_keywords=list(
                            getattr(connection.support_mailbox, "subject_keywords", None) or []
                        ),
                        email_labels=list(
                            message.get("labelIds") or message.get("label_ids") or []
                        ),
                    )
                except Exception:
                    db.rollback()
                    totals["errors"] += 1
                    page_had_errors = True
                    logger.exception(
                        "Email classification/ingestion failed; message will be retried: id=%s",
                        message_id,
                    )
                    continue

                logger.info(
                    "Gmail ingestion: message_id=%s outcome=%s reason=%s ticket_id=%s",
                    message_id,
                    outcome,
                    reason,
                    ticket.id if ticket else None,
                )

                if outcome in {"created", "skipped", "duplicate"}:
                    totals[outcome if outcome != "duplicate" else "duplicates"] += 1
                else:
                    totals["errors"] += 1

            # Do not advance pagination when any message failed. Successfully
            # processed messages are idempotent, so replaying this page is safe.
            if page_had_errors:
                connection.email_page_token = page_token
            elif next_page_token and next_page_token != page_token:
                connection.email_page_token = next_page_token

            elif len(messages) >= effective_batch_size:
                # Never advance the checkpoint when a full page has no cursor.
                totals["errors"] += 1

                logger.error(
                    "Gmail returned a full batch without a pagination cursor "
                    "for connection %s; checkpoint was not advanced",
                    connection.id,
                )

            else:
                connection.email_page_token = None
                connection.last_email_sync_at = datetime.now(timezone.utc)

            db.commit()

        except Exception:
            db.rollback()
            totals["errors"] += 1

            logger.exception(
                "Email polling failed for connection %s",
                connection.id,
            )

    return totals
