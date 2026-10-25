"""User-scoped, purpose-aware Composio tool discovery and execution."""

from __future__ import annotations
import logging
from typing import Any
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.connector_connection import ConnectorConnection
from app.tools.registry import PROVIDERS, classify_tool_name
from app.services.composio_client import get_composio_client

logger = logging.getLogger(__name__)


def get_connected_providers(db: Session, user_id: uuid.UUID) -> list[str]:
    rows = db.scalars(
        select(ConnectorConnection).where(
            ConnectorConnection.user_id == user_id,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
        )
    ).all()
    return list(
        dict.fromkeys(row.provider for row in rows if row.provider in PROVIDERS)
    )


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", None) or getattr(tool, "slug", None) or "")


def _connections_for_action(
    db: Session, user_id: uuid.UUID, provider: str, access: str
) -> list[ConnectorConnection]:
    query = select(ConnectorConnection).where(
        ConnectorConnection.user_id == user_id,
        ConnectorConnection.provider == provider,
        ConnectorConnection.status == "connected",
        ConnectorConnection.connected_account_id.is_not(None),
    )
    rows = db.scalars(query.order_by(ConnectorConnection.created_at.asc())).all()
    if provider != "gmail":
        return [row for row in rows if row.purpose == "general"] or rows[:1]
    if access == "write":
        preferred = [row for row in rows if row.purpose == "outbound_email"]
    else:
        preferred = [row for row in rows if row.purpose == "support_inbound"]
    # General connections remain usable for backward compatibility, but dedicated
    # role-specific connections always take precedence.
    return preferred or [row for row in rows if row.purpose == "general"]


def discover_composio_tools(
    db: Session,
    user_id: uuid.UUID,
    *,
    include_writes: bool = True,
    providers: list[str] | None = None,
) -> list[Any]:
    if not settings.composio_api_key.strip():
        return []
    client = get_composio_client()
    result: list[Any] = []
    for provider in providers or PROVIDERS:
        if provider not in PROVIDERS:
            continue
        read_connections = _connections_for_action(db, user_id, provider, "read")
        write_connections = (
            _connections_for_action(db, user_id, provider, "write")
            if include_writes
            else []
        )
        seen: set[tuple[str, str]] = set()
        for connection in read_connections + write_connections:
            try:
                tools = client.tools.get(
                    connection.composio_user_id,
                    toolkits=[provider],
                    connected_account_ids=[connection.connected_account_id],
                    limit=100,
                )
            except TypeError:
                # Do not silently fall back to user-wide accounts: that could send
                # mail from the wrong mailbox. Surface a configuration issue instead.
                logger.exception(
                    "Composio SDK does not support connected-account-scoped tool discovery"
                )
                continue
            except Exception:
                logger.exception(
                    "Failed to discover Composio tools for %s connection %s",
                    provider,
                    connection.id,
                )
                continue
            for tool in tools:
                name = _tool_name(tool)
                access = classify_tool_name(name, provider)
                if access != "read" and not (include_writes and access == "write"):
                    continue
                # Keep read and write variants from the correct role-specific account.
                eligible = connection in (
                    read_connections if access == "read" else write_connections
                )
                if not eligible:
                    continue
                key = (name, str(connection.connected_account_id))
                if key not in seen:
                    seen.add(key)
                    result.append(tool)
    return result


def invoke_composio_tool(
    db: Session, user_id: uuid.UUID, tool_name: str, arguments: dict[str, Any]
) -> Any:
    tools = discover_composio_tools(db, user_id, include_writes=True)
    tool = next((item for item in tools if _tool_name(item) == tool_name), None)
    if tool is None or classify_tool_name(tool_name) != "write":
        raise ValueError(
            "The requested Composio action is no longer allowlisted or available for the selected connection."
        )
    invoke = getattr(tool, "invoke", None)
    if not callable(invoke):
        raise RuntimeError("The discovered Composio tool does not support invocation.")
    return invoke(arguments)
