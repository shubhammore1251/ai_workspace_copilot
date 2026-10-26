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

    # Tool names are the identifiers presented to LangChain. If the same name
    # exists on multiple accounts, exposing both makes account selection
    # ambiguous. Fail closed rather than allowing last-one-wins behavior.
    name_counts: dict[str, int] = {}
    for tool in result:
        name = _tool_name(tool)
        name_counts[name] = name_counts.get(name, 0) + 1
    ambiguous = {name for name, count in name_counts.items() if count > 1}
    if ambiguous:
        logger.warning(
            "Hiding ambiguous Composio actions available on multiple connected accounts: %s",
            sorted(ambiguous),
        )
    return [tool for tool in result if _tool_name(tool) not in ambiguous]


def _provider_for_tool(tool_name: str) -> str | None:
    upper_name = tool_name.upper()
    return next((provider for provider in PROVIDERS if upper_name.startswith(provider.upper())), None)


def resolve_unique_connection_id(
    db: Session,
    user_id: uuid.UUID,
    provider: str,
    access: str,
) -> str:
    """Resolve one eligible connected account or fail on ambiguity.

    Gmail reads prefer support_inbound; writes prefer outbound_email. General
    connections are a compatibility fallback only when no role-specific
    connection exists.
    """
    if provider not in PROVIDERS or access not in {"read", "write"}:
        raise ValueError("Unsupported provider or access mode.")
    connections = _connections_for_action(db, user_id, provider, access)
    if len(connections) != 1:
        if not connections:
            raise ValueError(f"No eligible connected {provider} account is available for {access} actions.")
        raise ValueError(
            f"Multiple eligible {provider} accounts are connected. Select an account before executing this action."
        )
    return str(connections[0].connected_account_id)


def invoke_composio_tool(
    db: Session,
    user_id: uuid.UUID,
    tool_name: str,
    arguments: dict[str, Any],
    connected_account_id: str,
) -> Any:
    """Invoke an allowlisted write only on its persisted connected account."""
    provider = _provider_for_tool(tool_name)
    if provider is None or classify_tool_name(tool_name, provider) != "write":
        raise ValueError("The requested Composio action is not allowlisted.")
    eligible_account_id = resolve_unique_connection_id(db, user_id, provider, "write")
    if eligible_account_id != str(connected_account_id):
        raise ValueError("The approved action's connected account is no longer the eligible account.")

    tools = discover_composio_tools(
        db,
        user_id,
        include_writes=True,
        providers=[provider],
    )
    tool = next((item for item in tools if _tool_name(item) == tool_name), None)
    if tool is None:
        raise ValueError("The requested Composio action is no longer available for the selected connection.")
    invoke = getattr(tool, "invoke", None)
    if not callable(invoke):
        raise RuntimeError("The discovered Composio tool does not support invocation.")
    return invoke(arguments)
