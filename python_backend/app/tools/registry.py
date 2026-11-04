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
PROVIDER_REGISTRY: dict[str, dict[str, object]] = {
    "gmail": {"name": "Gmail", "aliases": ("gmail",), "category": "email", "logo_url": "logos:google-gmail", "setting": "composio_gmail_auth_config_id"},
    "googlesheets": {"name": "Google Sheets", "aliases": ("google sheets", "google sheet", "sheets", "spreadsheet"), "category": "productivity", "logo_url": "thesvg-color:google-sheets-2026", "setting": "composio_google_sheets_auth_config_id"},
    "googledrive": {"name": "Google Drive", "aliases": ("google drive", "drive"), "category": "storage", "logo_url": "logos:google-drive", "setting": "composio_google_drive_auth_config_id"},
    "trello": {"name": "Trello", "aliases": ("trello",), "category": "project_management", "logo_url": "devicon:trello", "setting": "composio_trello_auth_config_id"},
    "microsoft_teams": {"name": "Microsoft Teams", "aliases": ("microsoft teams", "teams"), "category": "communication", "logo_url": "selfhst:microsoft-teams", "setting": "composio_microsoft_teams_auth_config_id"},
    "jira": {"name": "Jira", "aliases": ("jira",), "category": "project_management", "logo_url": "logos:jira", "setting": "composio_jira_auth_config_id"},
    "googlecalendar": {"name": "Google Calendar", "aliases": ("google calendar",), "category": "calendar", "logo_url": "logos:google-calendar", "setting": "composio_google_calendar_auth_config_id"},
    "slack": {"name": "Slack", "aliases": ("slack",), "category": "communication", "logo_url": "devicon:slack", "setting": "composio_slack_auth_config_id"},
    "outlook": {"name": "Outlook", "aliases": ("microsoft outlook", "outlook"), "category": "email", "logo_url": "thesvg-color:microsoft-outlook", "setting": "composio_outlook_auth_config_id"},
    "notion": {"name": "Notion", "aliases": ("notion",), "category": "productivity", "logo_url": "devicon:notion", "setting": "composio_notion_auth_config_id"},
    "hubspot": {"name": "HubSpot", "aliases": ("hubspot",), "category": "crm", "logo_url": "thesvg-color:hubspot", "setting": "composio_hubspot_auth_config_id"},
    "zendesk": {"name": "Zendesk", "aliases": ("zendesk",), "category": "support", "logo_url": "thesvg-color:zendesk", "setting": "composio_zendesk_auth_config_id"},
}

# Keep the existing public constant for callers; new integrations are registered
# once in PROVIDER_REGISTRY and automatically participate in routing/discovery.
PROVIDERS = tuple(PROVIDER_REGISTRY)


def resolve_provider_mentions(query: str) -> list[str]:
    """Resolve provider names from registration metadata, longest aliases first."""
    lowered = " ".join(str(query).casefold().split())
    matches: list[tuple[int, str]] = []
    for provider, metadata in PROVIDER_REGISTRY.items():
        aliases = metadata.get("aliases", ())
        if any(re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", lowered)
               for alias in aliases):
            matches.append((max((len(alias) for alias in aliases
                                 if re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", lowered)),
                                default=0), provider))
    matches.sort(reverse=True)
    return list(dict.fromkeys(provider for _, provider in matches))


def providers_by_category(category: str) -> list[str]:
    return [
        provider for provider, metadata in PROVIDER_REGISTRY.items()
        if metadata.get("category") == category
    ]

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
