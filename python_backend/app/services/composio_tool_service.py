"""User-scoped, purpose-aware Composio tool discovery and execution."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.connector_connection import ConnectorConnection
from app.services.composio_client import get_composio_client
from app.tools.registry import PROVIDERS, classify_tool_name, provider_for_tool_name

logger = logging.getLogger(__name__)


def get_connected_providers(db: Session, user_id: uuid.UUID) -> list[str]:
    rows = db.scalars(
        select(ConnectorConnection).where(
            ConnectorConnection.user_id == user_id,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
        )
    ).all()
    return list(dict.fromkeys(row.provider for row in rows if row.provider in PROVIDERS))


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
        # Non-email integrations use general-purpose connections only. Preserve
        # every eligible account so writes can fail closed on account ambiguity.
        return [row for row in rows if row.purpose == "general"]
    if access == "write":
        preferred = [row for row in rows if row.purpose == "outbound_email"]
    else:
        preferred = [row for row in rows if row.purpose == "support_inbound"]
    # General connections remain usable for backward compatibility, but dedicated
    # role-specific connections always take precedence.
    return preferred or [row for row in rows if row.purpose == "general"]


def _wrap_tool_for_connection(client: Any, tool: Any, connection: ConnectorConnection) -> Any:
    """Bind a discovered LangChain tool to one persisted Composio account.

    ``Tools.get`` in the installed Composio SDK does not accept
    ``connected_account_ids``. Discovery is therefore toolkit-scoped, while every
    invocation is explicitly pinned with ``connected_account_id`` through the
    SDK's execute API. This avoids falling back to whichever account Composio
    might otherwise select for the user.
    """
    from langchain_core.tools import StructuredTool

    name = _tool_name(tool)
    if not name:
        raise ValueError("Composio returned a tool without a name.")

    args_schema = getattr(tool, "args_schema", None)
    if args_schema is None:
        raise ValueError(f"Composio tool {name} has no argument schema; refusing to expose it.")

    description = str(getattr(tool, "description", "") or name)
    version = getattr(tool, "version", None) or getattr(tool, "version_id", None)
    composio_user_id = connection.composio_user_id
    connected_account_id = str(connection.connected_account_id)

    def execute_scoped(**arguments: Any) -> Any:
        return client.tools.execute(
            name,
            arguments=arguments,
            user_id=composio_user_id,
            connected_account_id=connected_account_id,
            dangerously_skip_version_check=True,
        )


    return StructuredTool.from_function(
        func=execute_scoped,
        name=name,
        description=description,
        args_schema=args_schema,
    )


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
    seen: set[tuple[str, str]] = set()

    for provider in providers or PROVIDERS:
        if provider not in PROVIDERS:
            continue

        read_connections = _connections_for_action(db, user_id, provider, "read")
        write_connections = (
            _connections_for_action(db, user_id, provider, "write") if include_writes else []
        )
        connections = list(dict.fromkeys(read_connections + write_connections))
        if not connections:
            continue

        # Tools.get supports user/toolkit discovery, not connected-account filters.
        # Fetch schemas once per Composio user, then wrap each tool with an
        # explicit account-scoped executor below.
        tools_by_composio_user: dict[str, list[Any]] = {}
        for connection in connections:
            composio_user_id = connection.composio_user_id
            if composio_user_id in tools_by_composio_user:
                continue
            try:
                tools_by_composio_user[composio_user_id] = list(
                    client.tools.get(
                        composio_user_id,
                        toolkits=[provider],
                        limit=100,
                    )
                )

                logger.info(
                    "Composio discovery: provider=%s user_id=%s tool_count=%d tools=%s",
                    provider,
                    composio_user_id,
                    len(tools_by_composio_user[composio_user_id]),
                    [_tool_name(tool) for tool in tools_by_composio_user[composio_user_id]],
                )
            except Exception:
                logger.exception(
                    "Failed to discover Composio tools for provider %s", provider
                )
                tools_by_composio_user[composio_user_id] = []

        for connection in connections:
            connection_tools = tools_by_composio_user.get(connection.composio_user_id, [])
            for tool in connection_tools:
                name = _tool_name(tool)
                access = classify_tool_name(name, provider)
                if access != "read" and not (include_writes and access == "write"):
                    continue

                eligible_connections = read_connections if access == "read" else write_connections
                if connection not in eligible_connections:
                    continue

                key = (name, str(connection.connected_account_id))
                if key in seen:
                    continue
                try:
                    scoped_tool = _wrap_tool_for_connection(client, tool, connection)
                except Exception:
                    logger.exception(
                        "Failed to create account-scoped wrapper for %s on connection %s",
                        name,
                        connection.id,
                    )
                    continue
                seen.add(key)
                result.append(scoped_tool)

    # LangChain tool names must be unique. If multiple eligible accounts expose
    # the same action, hide it rather than letting the model choose ambiguously.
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
    return provider_for_tool_name(tool_name)


def resolve_unique_connection_id(
    db: Session,
    user_id: uuid.UUID,
    provider: str,
    access: str,
) -> str:
    """Resolve one eligible connected account or fail on ambiguity."""
    if provider not in PROVIDERS or access not in {"read", "write"}:
        raise ValueError("Unsupported provider or access mode.")
    connections = _connections_for_action(db, user_id, provider, access)
    if len(connections) != 1:
        if not connections:
            raise ValueError(
                f"No eligible connected {provider} account is available for {access} actions."
            )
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
