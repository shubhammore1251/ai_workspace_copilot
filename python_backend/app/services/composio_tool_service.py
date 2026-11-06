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
from app.tools.registry import PROVIDERS, PROVIDER_REGISTRY, classify_tool_name, provider_for_tool_name, catalog_action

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



def get_integration_registry(db: Session, user_id: uuid.UUID) -> list[dict[str, Any]]:
    """Return authoritative provider registration and user connection state."""
    rows = db.scalars(
        select(ConnectorConnection).where(ConnectorConnection.user_id == user_id)
    ).all()
    connected_rows: dict[str, list[ConnectorConnection]] = {}
    for row in rows:
        if (
            row.provider in PROVIDER_REGISTRY
            and row.status == "connected"
            and row.connected_account_id
        ):
            connected_rows.setdefault(row.provider, []).append(row)
    return [
        {
            "provider": provider,
            "name": metadata["name"],
            "aliases": list(metadata.get("aliases", ())),
            "category": metadata.get("category", "other"),
            "supported": True,
            "connected": provider in connected_rows,
            "connections": [
                {
                    "display_name": row.display_name,
                    "purpose": row.purpose,
                }
                for row in connected_rows.get(provider, [])
            ],
            "capabilities": {
                "tool_schemas": "discovered_dynamically_after_intent_resolution",
                "reads": "execute_immediately",
                "mutations": "persisted_approval_required",
                "destructive": "blocked_by_policy",
            },
        }
        for provider, metadata in PROVIDER_REGISTRY.items()
    ]


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", None) or getattr(tool, "slug", None) or "")


def _connections_for_action(
    db: Session,
    user_id: uuid.UUID,
    provider: str,
    access: str = "read",
    connection_id: uuid.UUID | None = None,
) -> list[ConnectorConnection]:
    """Select eligible accounts, honoring an explicit account selection first.

    An explicit connection ID disables automatic purpose-based preference. The
    selected account is still subject to provider safety rules: Gmail
    support_inbound accounts remain read-only.
    """
    query = select(ConnectorConnection).where(
        ConnectorConnection.user_id == user_id,
        ConnectorConnection.provider == provider,
        ConnectorConnection.status == "connected",
        ConnectorConnection.connected_account_id.is_not(None),
    )
    if connection_id is not None:
        query = query.where(ConnectorConnection.id == connection_id)

    rows = db.scalars(query.order_by(ConnectorConnection.created_at.asc())).all()
    # Keep these checks in Python as defense in depth and for lightweight DB
    # adapters used by tests.
    rows = [
        row for row in rows
        if row.provider == provider
        and row.status == "connected"
        and row.connected_account_id
        and (connection_id is None or row.id == connection_id)
    ]

    if connection_id is not None:
        if provider == "gmail" and access in {"write", "destructive", "permission"}:
            return [row for row in rows if row.purpose == "general"]
        return rows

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

    # Audit the exact application-owned connection and Composio account used.
    # Never resolve an account by provider/user alone at execution time.
    logger.info(
        "Composio execution account pinned: user_id=%s provider=%s "
        "connection_id=%s composio_user_id=%s connected_account_id=%s tool=%s",
        connection.user_id,
        connection.provider,
        connection.id,
        composio_user_id,
        connected_account_id,
        tool_name,
    )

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

    # The persisted row is authoritative. Do not accept an account ID supplied
    # by the model, request payload, or stale in-memory connection object.
    if (
        not persisted_connection.composio_user_id
        or not persisted_connection.connected_account_id
    ):
        raise ValueError("The connected account identifiers are incomplete.")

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
    connection_id: uuid.UUID | None = None,
) -> list[Any]:
    """Discover tools for application-owned connections only.

    When connection_id is supplied, every returned wrapper is pinned to that
    exact user's persisted connected_account_id. Composio discovery supplies
    schemas only; execution always uses the persisted account ID. Gmail
    support-inbound connections are read-only. General connections may
    expose reads and, when requested, non-destructive writes for approval.
    Destructive, permission-changing, and unknown actions remain hidden.
    """
    if not settings.composio_api_key.strip():
        return []

    client = get_composio_client()
    result: list[Any] = []
    seen: set[tuple[str, str]] = set()

    for provider in providers or PROVIDERS:
        if provider not in PROVIDERS:
            continue

        connection_access: dict[str, tuple[ConnectorConnection, set[str]]] = {}
        access_modes = ("read", "write") if include_writes else ("read",)
        for access in access_modes:
            for connection in _connections_for_action(
                db,
                user_id,
                provider,
                access,
                connection_id=connection_id,
            ):
                key = str(connection.id)
                if key not in connection_access:
                    connection_access[key] = (connection, set())
                connection_access[key][1].add(access)

        if not connection_access:
            continue

        tools_by_composio_user: dict[str, list[Any]] = {}
        for connection, _allowed_access in connection_access.values():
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
                    "Composio discovery provider=%s user_id=%s tool_count=%d",
                    provider,
                    composio_user_id,
                    len(tools_by_composio_user[composio_user_id]),
                )
            except Exception:
                logger.exception(
                    "Failed to discover Composio tools for provider %s",
                    provider,
                )
                tools_by_composio_user[composio_user_id] = []

        for connection, allowed_access in connection_access.values():
            for tool in tools_by_composio_user.get(connection.composio_user_id, []):
                name = _tool_name(tool)
                access = classify_tool_name(name, provider)
                if access not in allowed_access or catalog_action(name, provider) is None:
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

    # LangChain tool names must be unique. Never let the model select an
    # account implicitly when the same action is connected more than once.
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
