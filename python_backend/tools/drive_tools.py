"""Google Drive and Sheets tool discovery adapters."""
from app.services.composio_tool_service import discover_composio_tools


def get_drive_tools(db, user_id, *, include_writes: bool = False):
    return discover_composio_tools(db, user_id, include_writes=include_writes, providers=["googledrive"])


def get_sheets_tools(db, user_id, *, include_writes: bool = False):
    return discover_composio_tools(db, user_id, include_writes=include_writes, providers=["googlesheets"])