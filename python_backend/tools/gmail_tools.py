"""Gmail tool discovery adapter; execution is policy-gated in the action agent."""
from app.services.composio_tool_service import discover_composio_tools


def get_gmail_tools(db, user_id, *, include_writes: bool = False):
    """Return allowlisted Gmail tools for a connected authenticated user."""
    return discover_composio_tools(db, user_id, include_writes=include_writes, providers=["gmail"])