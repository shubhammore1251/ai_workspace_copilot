"""Policy registry for user-scoped Composio capabilities.

Provider toolkits are discovered dynamically, but actions are classified by
known toolkit prefixes and conservative verb rules. Reads can run immediately.
Non-destructive writes can be proposed for approval, but must not execute until
an explicit persisted approval is granted.
Destructive and access-control operations fail closed.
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

# These are the stable Composio toolkit slugs used by connected_accounts and
# tools.get(). Action names use the corresponding uppercase action prefix.
PROVIDERS = (
    "gmail",
    "googlesheets",
    "googledrive",
    "trello",
    "microsoft_teams",
    "jira",
    "googlecalendar",
    "slack",
    "outlook",
    "notion",
    "hubspot",
    "zendesk",
)

PROVIDER_ACTION_PREFIXES: dict[str, str] = {
    provider: provider.upper() for provider in PROVIDERS
}
READ_VERBS = (
    "SEARCH", "LIST", "GET", "FETCH", "READ", "FIND", "DOWNLOAD",
    "QUERY", "LOOKUP", "RETRIEVE", "VIEW", "COUNT", "CHECK", "DESCRIBE",
    "ENUMERATE", "PULL", "LOAD", "EXPORT", "BATCH_GET", "BATCH_LIST",
    "BATCH_SEARCH",
)
WRITE_VERBS = (
    "CREATE", "UPDATE", "INSERT", "APPEND", "UPLOAD", "MOVE", "MODIFY",
    "WRITE", "SEND", "REPLY", "FORWARD", "POST", "ADD", "ASSIGN",
    "COMPLETE", "CLOSE", "RESOLVE", "TRANSITION", "COMMENT", "MARK",
    "PIN", "SNOOZE", "DRAFT", "ATTACH", "SUBMIT", "REOPEN", "EDIT",
    "BATCH_CREATE", "BATCH_UPDATE", "BATCH_APPEND", "BATCH_SEND",
)
DENIED_ACTION_TOKENS = (
    "DELETE", "TRASH", "REMOVE", "PERMANENT", "DESTROY", "PURGE", "ARCHIVE",
    "SHARE", "PERMISSION", "GRANT", "REVOKE", "INVITE", "DEACTIVATE", "DISABLE",
)


def _normalise_tool_name(name: str) -> str:
    return re.sub(r"[^A-Z0-9_]", "", str(name).upper())


def provider_for_tool_name(name: str) -> str | None:
    """Return the configured provider whose action prefix matches the name."""
    slug = _normalise_tool_name(name)
    matches = [
        provider for provider, prefix in PROVIDER_ACTION_PREFIXES.items()
        if slug.startswith(prefix + "_")
    ]
    if not matches:
        return None
    return max(matches, key=lambda item: len(PROVIDER_ACTION_PREFIXES[item]))


def classify_tool_name(name: str, provider: str | None = None) -> str | None:
    """Classify an action as read/write, rejecting unknown or high-risk actions.

    The Tools Agent exposes only read actions. Write classification remains useful
    for policy checks, but no write tool is currently surfaced or executed.
    Delete/trash/removal and access-control actions always fail closed.
    """
    slug = _normalise_tool_name(name)
    if not slug:
        return None
    detected_provider = provider_for_tool_name(slug)
    if detected_provider is None or (provider is not None and provider != detected_provider):
        return None

    action = slug[len(PROVIDER_ACTION_PREFIXES[detected_provider]) + 1:]
    if not action:
        return None

    tokens = action.split("_")
    if any(token in DENIED_ACTION_TOKENS for token in tokens):
        return None

    # Compound verbs cover common batch actions (for example BATCH_UPDATE).
    first_two = "_".join(tokens[:2]) if len(tokens) >= 2 else tokens[0]
    if first_two in WRITE_VERBS or tokens[0] in WRITE_VERBS:
        return "write"
    # A mixed action containing a mutation is never treated as read-only.
    if any(token in WRITE_VERBS for token in tokens):
        return "write"
    if first_two in READ_VERBS or tokens[0] in READ_VERBS:
        return "read"
    return None


def classify_action_request(query: str) -> dict:
    """Classify a small set of natural-language examples for legacy callers."""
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
