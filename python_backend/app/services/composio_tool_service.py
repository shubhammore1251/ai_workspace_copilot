"""User-scoped, allowlisted Composio tool discovery and execution."""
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
    return [row.provider for row in rows if row.provider in PROVIDERS]


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", None) or getattr(tool, "slug", None) or "")


def discover_composio_tools(db: Session, user_id: uuid.UUID, *, include_writes: bool = True, providers: list[str] | None = None) -> list[Any]:
    """Return only tools from this user's connected supported toolkits."""
    if not settings.composio_api_key.strip():
        return []
    connected_providers = get_connected_providers(db, user_id)
    if providers is not None:
        connected_providers = [provider for provider in connected_providers if provider in providers]
    if not connected_providers:
        return []
    client = get_composio_client()
    result: list[Any] = []
    for provider in connected_providers:
        try:
            tools = client.tools.get(str(user_id), toolkits=[provider], limit=100)
            for tool in tools:
                name = _tool_name(tool)
                access = classify_tool_name(name, provider)
                if access == "read" or (include_writes and access == "write"):
                    result.append(tool)
        except Exception:
            logger.exception("Failed to discover allowlisted Composio tools for %s", provider)
    return result


def invoke_composio_tool(db: Session, user_id: uuid.UUID, tool_name: str, arguments: dict[str, Any]) -> Any:
    """Re-discover and invoke a previously approved write action."""
    tools = discover_composio_tools(db, user_id, include_writes=True)
    tool = next((item for item in tools if _tool_name(item) == tool_name), None)
    if tool is None or classify_tool_name(tool_name) != "write":
        raise ValueError("The requested Composio action is no longer allowlisted or available.")
    invoke = getattr(tool, "invoke", None)
    if not callable(invoke):
        raise RuntimeError("The discovered Composio tool does not support invocation.")
    return invoke(arguments)
