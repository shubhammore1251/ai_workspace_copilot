"""Policy registry for Composio-backed capabilities.

Only the supported Gmail, Drive and Sheets toolkits are considered. Read tools
are limited by action-name patterns; write tools must match explicit prefixes
and are never executed until a user approves a persisted task.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ToolCapability:
    key: str
    provider: str
    operation: str
    access: str
    requires_approval: bool


ALLOWLIST: tuple[ToolCapability, ...] = (
    ToolCapability("gmail_search", "gmail", "search_messages", "read", False),
    ToolCapability("gmail_read", "gmail", "read_message", "read", False),
    ToolCapability("gmail_send", "gmail", "send_email", "write", True),
    ToolCapability("gmail_draft", "gmail", "create_draft", "write", True),
    ToolCapability("drive_search", "googledrive", "search_files", "read", False),
    ToolCapability("drive_read", "googledrive", "read_file", "read", False),
    ToolCapability("drive_create", "googledrive", "create_file", "write", True),
    ToolCapability("sheets_read", "googlesheets", "read_values", "read", False),
    ToolCapability("sheets_write", "googlesheets", "update_values", "write", True),
)

PROVIDERS = ("gmail", "googledrive", "googlesheets")
READ_VERBS = ("SEARCH", "LIST", "GET", "FETCH", "READ", "FIND", "DOWNLOAD", "QUERY", "LOOKUP", "RETRIEVE", "VIEW")
WRITE_PREFIXES = (
    "GMAIL_SEND_EMAIL", "GMAIL_CREATE_DRAFT", "GMAIL_REPLY_TO_THREAD",
    "GOOGLEDRIVE_CREATE_FILE", "GOOGLEDRIVE_UPLOAD_FILE", "GOOGLEDRIVE_UPDATE_FILE",
    "GOOGLESHEETS_CREATE_SPREADSHEET", "GOOGLESHEETS_UPDATE_SPREADSHEET",
    "GOOGLESHEETS_BATCH_UPDATE_SPREADSHEET", "GOOGLESHEETS_APPEND_VALUES",
    "GOOGLESHEETS_UPDATE_VALUES",
)


def _normalise_tool_name(name: str) -> str:
    return re.sub(r"[^A-Z0-9_]", "", str(name).upper())


def classify_tool_name(name: str, provider: str | None = None) -> str | None:
    """Return read/write only for the bounded toolkit/action allowlist."""
    slug = _normalise_tool_name(name)
    if not slug:
        return None
    if provider and provider not in PROVIDERS:
        return None
    if any(slug.startswith(prefix) for prefix in WRITE_PREFIXES):
        if provider and not slug.startswith(provider.upper()):
            return None
        return "write"
    if any(slug.startswith(provider.upper()) for provider in PROVIDERS):
        # Mutating verbs are denied before the read allowlist is considered.
        if any(token in slug for token in ("DELETE", "TRASH", "REMOVE", "SEND", "CREATE", "UPDATE", "INSERT", "APPEND", "UPLOAD", "MOVE", "MODIFY", "WRITE", "REPLY", "FORWARD")):
            return None
        if any(token in slug for token in READ_VERBS):
            return "read"
    return None


def classify_action_request(query: str) -> dict:
    text = query.lower()
    candidates = (
        (("send", "email"), "gmail_send"), (("send", "mail"), "gmail_send"),
        (("draft", "email"), "gmail_draft"), (("search", "email"), "gmail_search"),
        (("find", "email"), "gmail_search"), (("read", "email"), "gmail_read"),
        (("search", "drive"), "drive_search"), (("find", "file"), "drive_search"),
        (("read", "file"), "drive_read"), (("create", "document"), "drive_create"),
        (("create", "file"), "drive_create"), (("read", "spreadsheet"), "sheets_read"),
        (("read", "sheet"), "sheets_read"), (("update", "spreadsheet"), "sheets_write"),
        (("write", "sheet"), "sheets_write"), (("update", "sheet"), "sheets_write"),
    )
    selected = None
    for phrases, key in candidates:
        if all(re.search(r"\b" + re.escape(phrase) + r"\b", text) for phrase in phrases):
            selected = next(item for item in ALLOWLIST if item.key == key)
            break
    if selected is None:
        return {"allowlisted": False, "capability": None, "provider": None, "operation": None,
                "access": "unknown", "requires_approval": True}
    return {"allowlisted": True, "capability": selected.key, "provider": selected.provider,
            "operation": selected.operation, "access": selected.access,
            "requires_approval": selected.requires_approval}
