"""Batch-oriented Composio Gmail ingestion.

Run periodically with the worker CLI or the Inngest cron function.

Only explicitly configured support_inbound Gmail connections are polled.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from email.utils import parseaddr
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.services.ticket_thread_service import append_customer_reply
from app.services.composio_client import get_tools
from app.models.connector_connection import ConnectorConnection
from app.models.support_mailbox import SupportMailbox
from app.services.composio_client import get_composio_client
from app.services.external_ticket_ingestion import persist_external_ticket


logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 15
MAX_BATCH_SIZE = 20

GMAIL_FETCH_ACTION = "GMAIL_FETCH_EMAILS"
GMAIL_MARK_READ_ACTION = "GMAIL_ADD_LABEL_TO_EMAIL"
GMAIL_MARK_READ_FALLBACK_ACTIONS = ("GMAIL_MODIFY_MESSAGE",)


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", None) or getattr(tool, "slug", None) or "")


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
        raise RuntimeError("Unexpected Composio Gmail response format")

    if result.get("successful") is False:
        raise RuntimeError(f"Composio Gmail execution failed: {result.get('error')}")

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


def _discover_gmail_tool(
    connection: ConnectorConnection,
    action_name: str,
) -> tuple[str, set[str]]:
    """Discover a Gmail action and return its slug and input parameters."""
    client = get_composio_client()

    tools = get_tools(
        client,
        connection.composio_user_id,
        toolkits=[connection.toolkit_slug or "gmail"],
        limit=100,
    )

    for tool in tools:
        if _tool_name(tool).upper() == action_name:
            return action_name, _tool_parameters(tool)

    raise RuntimeError(
        f"Required Composio Gmail action {action_name} was not found. "
        "Check the connected account's Gmail permissions and execution allowlist."
    )


def _find_search_tool(
    db: Session | None,
    user_id: uuid.UUID,
    connection: ConnectorConnection,
) -> tuple[str, set[str]]:
    """Discover the Gmail fetch action for the supplied connected account.

    Keep the database and user arguments for compatibility with the worker's
    existing discovery contract; Composio scoping is enforced by the
    connection's Composio user and connected-account IDs at execution time.
    """
    del db, user_id
    return _discover_gmail_tool(connection, GMAIL_FETCH_ACTION)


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

    # Fetch all unread messages in Gmail's Primary inbox category.
    # Support keywords are classification hints, never Gmail retrieval filters.
    query = "in:inbox category:primary is:unread newer_than:30d"

    query_key = next(
        (key for key in ("query", "q", "search_query") if key in parameters),
        None,
    )

    if query_key is None:
        raise RuntimeError(
            "GMAIL_FETCH_EMAILS does not expose a supported query parameter. "
            "Refusing to fetch emails without the required unread inbox filtering."
        )

    arguments[query_key] = query

    pagination_key = next(
        (
            key
            for key in (
                "max_results",
                "maxResults",
                "limit",
                "page_size",
                "pageSize",
            )
            if key in parameters
        ),
        None,
    )

    if pagination_key is None:
        raise RuntimeError(
            "GMAIL_FETCH_EMAILS does not support bounded result pagination."
        )

    arguments[pagination_key] = batch_size

    if page_token:
        for key in ("page_token", "pageToken", "nextPageToken"):
            if key in parameters:
                arguments[key] = page_token
                break

    if "include_payload" in parameters:
        arguments["include_payload"] = True

    result = client.tools.execute(
        slug=tool_slug,
        user_id=connection.composio_user_id,
        connected_account_id=connection.connected_account_id,
        arguments=arguments,
        dangerously_skip_version_check=True,
    )

    return _normalize_messages(result)


def _mark_gmail_message_read(
    connection: ConnectorConnection,
    message_id: str,
) -> None:
    """Remove Gmail's UNREAD label after successful ticket processing."""
    client = get_composio_client()

    # Prefer the confirmed Composio action. The legacy action is retained as
    # a compatibility fallback for existing connected accounts/toolkits that
    # expose GMAIL_MODIFY_MESSAGE instead.
    action: str | None = None
    parameters: set[str] = set()
    discovery_errors: list[str] = []

    for candidate in (
        GMAIL_MARK_READ_ACTION,
        *GMAIL_MARK_READ_FALLBACK_ACTIONS,
    ):
        try:
            discovered_action, discovered_parameters = _discover_gmail_tool(
                connection,
                candidate,
            )
        except RuntimeError as exc:
            discovery_errors.append(str(exc))
            continue

        required = {"message_id", "remove_label_ids"}
        if required.issubset(discovered_parameters):
            action = discovered_action
            parameters = discovered_parameters
            break

        discovery_errors.append(
            f"{discovered_action} is missing required parameters: "
            f"{sorted(required - discovered_parameters)}"
        )

    if action is None:
        raise RuntimeError(
            "No supported Gmail mark-as-read action was found. "
            + "; ".join(discovery_errors)
        )

    arguments: dict[str, Any] = {
        "message_id": message_id,
        "remove_label_ids": ["UNREAD"],
    }

    if "user_id" in parameters:
        arguments["user_id"] = "me"

    result = client.tools.execute(
        slug=action,
        user_id=connection.composio_user_id,
        connected_account_id=connection.connected_account_id,
        arguments=arguments,
        dangerously_skip_version_check=True,
    )

    if isinstance(result, dict) and result.get("successful") is False:
        raise RuntimeError(f"Gmail mark-as-read failed: {result.get('error')}")


def poll_support_mailboxes(
    db: Session,
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_batches_per_connection: int = 1,
) -> dict[str, int]:
    """Poll enabled support mailboxes and ingest emails as external tickets."""
    if batch_size < 10 or batch_size > MAX_BATCH_SIZE:
        raise ValueError(f"batch_size must be between 10 and {MAX_BATCH_SIZE}")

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
            connection.support_mailbox = db.get(
                SupportMailbox,
                mailbox_id,
            )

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

            from app.services.usage_limits import effective_limits

            configured_limits, unlimited = effective_limits(db, connection.user_id)
            email_run_limit = (
                configured_limits["email_ingestion_per_run"]
                if not unlimited
                else MAX_BATCH_SIZE * max(1, max_batches_per_connection)
            )
            if email_run_limit <= 0:
                continue
            effective_batch_size = min(
                MAX_BATCH_SIZE,
                max(1, configured_batch_size),
                batch_size,
                email_run_limit,
            )
            fetched_this_run = 0

            # Traverse a bounded number of pages per poll.
            # Unread non-support messages must not permanently occupy
            # the first page.
            for _batch_index in range(max(1, max_batches_per_connection)):
                remaining_run = email_run_limit - fetched_this_run
                if remaining_run <= 0:
                    break
                messages, next_page_token = _fetch_batch(
                    db,
                    connection,
                    min(effective_batch_size, remaining_run),
                    page_token=page_token,
                )

                fetched_this_run += len(messages)
                if not messages:
                    page_token = next_page_token

                    if page_token:
                        connection.email_page_token = page_token
                        db.commit()
                        continue

                    connection.email_page_token = None
                    connection.last_email_sync_at = datetime.now(timezone.utc)
                    db.commit()
                    break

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
                    subject = _first(message, "subject", "Subject")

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
                        replied = append_customer_reply(
                            db,
                            connection.user_id,
                            thread_id=str(
                                _first(message, "threadId", "thread_id") or ""
                            ),
                            message_id=message_id,
                            sender=sender,
                            body=body,
                        )
                        outcome, ticket, reason = (
                            ("duplicate", replied, "thread_reply")
                            if replied
                            else persist_external_ticket(
                                db,
                                user_id=connection.user_id,
                                source="email",
                                external_id=(
                                    f"{connection.connected_account_id}:{message_id}"
                                ),
                                customer_email=sender or None,
                                subject=subject,
                                body=body,
                                event_source="composio_gmail",
                                subject_keywords=list(
                                    getattr(
                                        connection.support_mailbox,
                                        "subject_keywords",
                                        None,
                                    )
                                    or []
                                ),
                                email_labels=list(
                                    message.get("labelIds")
                                    or message.get("label_ids")
                                    or []
                                ),
                                email_delivery_metadata={
                                    "provider": "gmail",
                                    "connector_connection_id": str(connection.id),
                                    "connected_account_id": str(
                                        connection.connected_account_id
                                    ),
                                    "support_mailbox_id": (
                                        str(connection.support_mailbox_id)
                                        if connection.support_mailbox_id
                                        else None
                                    ),
                                    "original_message_id": message_id,
                                    "thread_id": _first(
                                        message, "threadId", "thread_id"
                                    )
                                    or None,
                                    "support_email": (
                                        connection.support_mailbox.support_email
                                        if connection.support_mailbox
                                        else None
                                    ),
                                },
                            )
                        )
                    except Exception:
                        db.rollback()
                        totals["errors"] += 1
                        page_had_errors = True

                        logger.exception(
                            "Email classification/ingestion failed; "
                            "message will be retried: id=%s",
                            message_id,
                        )
                        continue

                    logger.info(
                        "Gmail ingestion: message_id=%s outcome=%s "
                        "reason=%s ticket_id=%s",
                        message_id,
                        outcome,
                        reason,
                        ticket.id if ticket else None,
                    )

                    if outcome == "created":
                        totals["created"] += 1
                    elif outcome == "skipped":
                        totals["skipped"] += 1
                    elif outcome == "duplicate":
                        totals["duplicates"] += 1
                    else:
                        totals["errors"] += 1
                        page_had_errors = True
                        continue

                    # Only support emails associated with an existing
                    # ticket are marked read. Non-support emails stay unread.
                    if outcome == "created" or (
                        outcome == "duplicate" and ticket is not None
                    ):
                        try:
                            _mark_gmail_message_read(
                                connection,
                                message_id,
                            )

                            logger.info(
                                "Marked support email read: message_id=%s outcome=%s",
                                message_id,
                                outcome,
                            )
                        except Exception:
                            totals["errors"] += 1
                            page_had_errors = True

                            logger.exception(
                                "Ticket persisted but Gmail message "
                                "could not be marked read; it will be "
                                "retried: id=%s",
                                message_id,
                            )

                if page_had_errors:
                    # Replay this page next time. Successfully persisted
                    # tickets are idempotent, so they won't be recreated.
                    connection.email_page_token = page_token
                    db.commit()
                    break

                page_token = next_page_token
                connection.email_page_token = page_token
                db.commit()

                if not page_token:
                    connection.last_email_sync_at = datetime.now(timezone.utc)
                    db.commit()
                    break

        except Exception:
            db.rollback()
            totals["errors"] += 1

            logger.exception(
                "Email polling failed for connection %s",
                connection.id,
            )

    return totals
