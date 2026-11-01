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

    return list(
        dict.fromkeys(row.provider for row in rows if row.provider in PROVIDERS)
    )


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", None) or getattr(tool, "slug", None) or "")


def _connections_for_action(
    db: Session,
    user_id: uuid.UUID,
    provider: str,
    access: str = "read",
) -> list[ConnectorConnection]:
    """Select accounts appropriate for the requested operation."""
    query = select(ConnectorConnection).where(
        ConnectorConnection.user_id == user_id,
        ConnectorConnection.provider == provider,
        ConnectorConnection.status == "connected",
        ConnectorConnection.connected_account_id.is_not(None),
    )

    rows = db.scalars(query.order_by(ConnectorConnection.created_at.asc())).all()

    general = [row for row in rows if row.purpose == "general"]

    if provider != "gmail":
        return general

    if access in {"write", "destructive", "permission"}:
        return general

    preferred = [row for row in rows if row.purpose == "support_inbound"]
    return preferred or general


def _execute_for_connection(
    client: Any,
    connection: ConnectorConnection,
    tool_name: str,
    arguments: dict[str, Any],
) -> Any:
    """Execute a Composio tool using one persisted connected account."""
    composio_user_id = connection.composio_user_id
    connected_account_id = connection.connected_account_id

    if not composio_user_id or not connected_account_id:
        raise ValueError("The connection lacks Composio account identifiers.")

    return client.tools.execute(
        tool_name,
        arguments=arguments,
        user_id=composio_user_id,
        connected_account_id=str(connected_account_id),
        dangerously_skip_version_check=True,
    )


def execute_composio_tool_for_connection(
    db: Session,
    connection: ConnectorConnection,
    tool_name: str,
    arguments: dict[str, Any],
    *,
    expected_access: str,
) -> Any:
    """Execute a tool only when the persisted connection and access policy match.

    This helper does not itself authorize an unapproved write. Mutating actions
    must reach it through the approval service after approval has been recorded.
    """
    if expected_access not in {"read", "write", "destructive", "permission"}:
        raise ValueError("Unsupported expected access classification.")

    if not settings.composio_api_key.strip():
        raise RuntimeError("Composio is not configured.")

    persisted_connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == connection.id,
            ConnectorConnection.user_id == connection.user_id,
            ConnectorConnection.provider == connection.provider,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
        )
    )

    if persisted_connection is None:
        raise ValueError("The connected account is no longer available.")

    actual_provider = provider_for_tool_name(tool_name)
    actual_access = classify_tool_name(tool_name, persisted_connection.provider)

    if actual_provider != persisted_connection.provider:
        raise ValueError("The tool does not match the connected provider.")

    if actual_access != expected_access:
        raise ValueError(
            "The tool's access classification does not match the expected policy."
        )

    # Generic connector/tool execution keeps support_inbound read-only.
    # Customer replies are the sole exception and are handled by the dedicated
    # ticket_email_service, which permits only a thread reply after ticket approval
    # (or the deterministic automatic-send safety gate).
    if (
        persisted_connection.provider == "gmail"
        and persisted_connection.purpose == "support_inbound"
        and actual_access != "read"
    ):
        raise PermissionError("The support inbound Gmail connection is read-only.")

    client = get_composio_client()

    return _execute_for_connection(
        client,
        persisted_connection,
        tool_name,
        arguments,
    )


def _wrap_tool_for_connection(
    client: Any,
    tool: Any,
    connection: ConnectorConnection,
) -> Any:
    """Bind a LangChain tool to one persisted Composio account."""
    from langchain_core.tools import StructuredTool

    name = _tool_name(tool)

    if not name:
        raise ValueError("Composio returned a tool without a name.")

    args_schema = getattr(tool, "args_schema", None)

    if args_schema is None:
        raise ValueError(
            f"Composio tool {name} has no argument schema; refusing to expose it."
        )

    description = str(getattr(tool, "description", "") or name)

    def execute_scoped(**arguments: Any) -> Any:
        access = classify_tool_name(name, connection.provider)

        # Discovery may surface non-destructive writes so the agent can create
        # an approval request, but invoking a discovered wrapper must never
        # perform a mutation. Approved actions use the dedicated execution path.
        if access != "read":
            raise PermissionError(
                f"Tool {name} requires the persisted approval workflow and cannot execute directly."
            )

        return _execute_for_connection(
            client,
            connection,
            name,
            arguments,
        )

    return StructuredTool.from_function(
        func=execute_scoped,
        name=name,
        description=description,
        args_schema=args_schema,
        metadata={
            "connector_connection_id": str(connection.id),
            "provider": connection.provider,
            "connected_account_id": str(connection.connected_account_id),
        },
    )


def discover_composio_tools(
    db: Session,
    user_id: uuid.UUID,
    *,
    providers: list[str] | None = None,
    include_writes: bool = False,
) -> list[Any]:
    """Discover tools for the user's connected accounts.

    Reads are included by default. Non-destructive writes are included only
    when include_writes=True. Destructive, permission-changing, and unknown
    tools are not exposed by this discovery path.
    """
    if not settings.composio_api_key.strip():
        return []

    client = get_composio_client()
    result: list[Any] = []
    seen: set[tuple[str, str]] = set()

    access_modes = ("read", "write") if include_writes else ("read",)

    for provider in providers or PROVIDERS:
        if provider not in PROVIDERS:
            continue

        for access in access_modes:
            connections = _connections_for_action(
                db,
                user_id,
                provider,
                access,
            )

            if not connections:
                continue

            tools_by_composio_user: dict[str, list[Any]] = {}

            for connection in connections:
                composio_user_id = connection.composio_user_id

                if composio_user_id in tools_by_composio_user:
                    continue

                try:
                    discovered = list(
                        client.tools.get(
                            composio_user_id,
                            toolkits=[provider],
                            limit=100,
                        )
                    )
                    tools_by_composio_user[composio_user_id] = discovered

                    logger.info(
                        "Composio discovery provider=%s access=%s "
                        "user_id=%s tool_count=%d",
                        provider,
                        access,
                        composio_user_id,
                        len(discovered),
                    )
                except Exception:
                    logger.exception(
                        "Failed to discover Composio tools for provider %s",
                        provider,
                    )
                    tools_by_composio_user[composio_user_id] = []

            for connection in connections:
                connection_tools = tools_by_composio_user.get(
                    connection.composio_user_id,
                    [],
                )

                for tool in connection_tools:
                    name = _tool_name(tool)

                    if classify_tool_name(name, provider) != access:
                        continue

                    key = (name, str(connection.connected_account_id))

                    if key in seen:
                        continue

                    try:
                        scoped_tool = _wrap_tool_for_connection(
                            client,
                            tool,
                            connection,
                        )
                    except Exception:
                        logger.exception(
                            "Failed to create account-scoped wrapper for %s "
                            "on connection %s",
                            name,
                            connection.id,
                        )
                        continue

                    seen.add(key)
                    result.append(scoped_tool)

    # LangChain requires unique tool names. Hide actions available on multiple
    # accounts rather than allowing the model to choose an account ambiguously.
    name_counts: dict[str, int] = {}

    for tool in result:
        name = _tool_name(tool)
        name_counts[name] = name_counts.get(name, 0) + 1

    ambiguous = {name for name, count in name_counts.items() if count > 1}

    if ambiguous:
        logger.warning(
            "Hiding ambiguous Composio actions available on multiple "
            "connected accounts: %s",
            sorted(ambiguous),
        )

    return [tool for tool in result if _tool_name(tool) not in ambiguous]


def _provider_for_tool(tool_name: str) -> str | None:
    return provider_for_tool_name(tool_name)
