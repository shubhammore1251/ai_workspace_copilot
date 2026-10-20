"""Explicitly allowlisted integration capabilities and approval policy.

This registry is descriptive until an approved-action worker is implemented.
It deliberately does not execute Composio actions.
"""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ToolCapability:
    key: str
    provider: str
    operation: str
    access: str
    requires_approval: bool
    executor_enabled: bool = False


ALLOWLIST: tuple[ToolCapability, ...] = (
    ToolCapability("gmail_search", "gmail", "search_messages", "read", False),
    ToolCapability("gmail_read", "gmail", "read_message", "read", False),
    ToolCapability("gmail_send", "gmail", "send_email", "write", True),
    ToolCapability("drive_search", "googledrive", "search_files", "read", False),
    ToolCapability("drive_read", "googledrive", "read_file", "read", False),
    ToolCapability("drive_create", "googledrive", "create_file", "write", True),
    ToolCapability("sheets_read", "googlesheets", "read_values", "read", False),
    ToolCapability("sheets_write", "googlesheets", "update_values", "write", True),
)


def classify_action_request(query: str) -> dict:
    """Map common explicit requests to allowlisted capabilities without execution."""
    text = query.lower()
    candidates = (
        (("send", "email"), "gmail_send"),
        (("send", "mail"), "gmail_send"),
        (("search", "email"), "gmail_search"),
        (("find", "email"), "gmail_search"),
        (("read", "email"), "gmail_read"),
        (("search", "drive"), "drive_search"),
        (("find", "file"), "drive_search"),
        (("read", "file"), "drive_read"),
        (("create", "document"), "drive_create"),
        (("create", "file"), "drive_create"),
        (("read", "spreadsheet"), "sheets_read"),
        (("read", "sheet"), "sheets_read"),
        (("update", "spreadsheet"), "sheets_write"),
        (("write", "sheet"), "sheets_write"),
        (("update", "sheet"), "sheets_write"),
    )
    selected = None
    for phrases, key in candidates:
        if all(re.search(r"\b" + re.escape(phrase) + r"\b", text) for phrase in phrases):
            selected = next(item for item in ALLOWLIST if item.key == key)
            break

    if selected is None:
        return {
            "allowlisted": False,
            "capability": None,
            "provider": None,
            "operation": None,
            "access": "unknown",
            "requires_approval": True,
            "executor_enabled": False,
        }

    return {
        "allowlisted": True,
        "capability": selected.key,
        "provider": selected.provider,
        "operation": selected.operation,
        "access": selected.access,
        "requires_approval": selected.requires_approval,
        "executor_enabled": selected.executor_enabled,
    }
