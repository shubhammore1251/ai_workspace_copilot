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
)

# These are the stable Composio toolkit slugs used by connected_accounts and
# tools.get(). Action names use the corresponding uppercase action prefix.
PROVIDER_REGISTRY: dict[str, dict[str, object]] = {
    "gmail": {
        "name": "Gmail",
        "aliases": ("gmail",),
        "category": "email",
        "logo_url": "logos:google-gmail",
        "setting": "composio_gmail_auth_config_id",
        "implemented": True,
    },
    "slack": {
        "name": "Slack",
        "aliases": ("slack",),
        "category": "communication",
        "logo_url": "devicon:slack",
        "setting": "composio_slack_auth_config_id",
        "implemented": True,
    },
    "hubspot": {
        "name": "HubSpot",
        "aliases": ("hubspot", "hub spot"),
        "category": "crm",
        "logo_url": "thesvg-color:hubspot",
        "setting": "composio_hubspot_auth_config_id",
        "implemented": True,
    },
    "trello": {
        "name": "Trello",
        "aliases": ("trello",),
        "category": "project_management",
        "logo_url": "devicon:trello",
        "setting": "composio_trello_auth_config_id",
        "implemented": False,
    },
    "zendesk": {
        "name": "Zendesk",
        "aliases": ("zendesk",),
        "category": "support",
        "logo_url": "thesvg-color:zendesk",
        "setting": "composio_zendesk_auth_config_id",
        "implemented": False,
    },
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
        if any(
            re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", lowered)
            for alias in aliases
        ):
            matches.append(
                (
                    max(
                        (
                            len(alias)
                            for alias in aliases
                            if re.search(
                                r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])",
                                lowered,
                            )
                        ),
                        default=0,
                    ),
                    provider,
                )
            )
    matches.sort(reverse=True)
    return list(dict.fromkeys(provider for _, provider in matches))


def providers_by_category(category: str) -> list[str]:
    return [
        provider
        for provider, metadata in PROVIDER_REGISTRY.items()
        if metadata.get("category") == category
    ]


# Automation builder intentionally exposes only the small, reviewed set of
# actions that make sense as ticket-triggered workflows. This is separate from
# the broader integration catalog used by the Ticket Assistant.
AUTOMATION_ACTION_ALLOWLIST: dict[str, frozenset[str]] = {
    "gmail": frozenset(
        {
            "GMAIL_SEND_EMAIL",
            "GMAIL_SEND_DRAFT",
        }
    ),
    "slack": frozenset(
        {
            "SLACK_CHAT_POST_MESSAGE",
        }
    ),
    "hubspot": frozenset(
        {
            "HUBSPOT_CREATE_NOTE",
            "HUBSPOT_CREATE_TICKET",
            "HUBSPOT_UPDATE_TICKET",
        }
    ),
}


# Product-facing action catalog. Composio may expose hundreds of toolkit
# operations; only these reviewed actions are selectable in the workspace UI.
# Keys are exact Composio action names so unknown/future operations fail closed.
ACTION_CATALOG: dict[str, dict[str, object]] = {
    # Only actions verified working end-to-end are enabled in the initial
    # catalog. Add further actions individually after their Composio slug,
    # schema, and execution path have been verified.
    "GMAIL_FETCH_EMAILS": {
        "provider": "gmail",
        "label": "Fetch emails",
        "description": "Read recent emails from the connected inbox.",
        "user_action_id": "gmail.fetch_emails",
        "ticket_assistant": True,
    },
    "GMAIL_SEND_EMAIL": {
        "provider": "gmail",
        "label": "Send email",
        "description": "Send an email after approval.",
        "user_action_id": "gmail.send_email",
        "ticket_assistant": True,
    },
    "GMAIL_SEND_DRAFT": {
        "provider": "gmail",
        "label": "Send draft",
        "description": "Send an existing draft after approval.",
        "user_action_id": "gmail.send_draft",
        "ticket_assistant": True,
    },
    "GMAIL_LIST_DRAFTS": {
        "provider": "gmail",
        "label": "List drafts",
        "description": "Internal operation used to populate the Send Draft selector.",
        "user_action_id": "gmail.list_drafts",
        "ticket_assistant": False,
    },
    "SLACK_LIST_CONVERSATIONS": {
        "provider": "slack",
        "label": "List channels",
        "description": "List channels in the connected Slack workspace.",
        "user_action_id": "slack.list_channels",
        "ticket_assistant": True,
    },
    "SLACK_FETCH_CONVERSATION_HISTORY": {
        "provider": "slack",
        "label": "Read channel messages",
        "description": "Read recent messages from a channel.",
        "user_action_id": "slack.read_channel_messages",
        "ticket_assistant": True,
    },
    "SLACK_CHAT_POST_MESSAGE": {
        "provider": "slack",
        "label": "Post message",
        "description": "Post a message after approval.",
        "user_action_id": "slack.post_message",
        "ticket_assistant": True,
    },
    # HubSpot CRM context actions retained from the configured toolkit allowlist.
    "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA": {
        "provider": "hubspot",
        "label": "Search contacts",
        "description": "Search HubSpot contacts by criteria.",
        "user_action_id": "hubspot.find_contacts",
        "ticket_assistant": True,
    },
    "HUBSPOT_SEARCH_COMPANIES": {
        "provider": "hubspot",
        "label": "Search companies",
        "description": "Search HubSpot companies.",
        "user_action_id": "hubspot.search.companies",
        "ticket_assistant": False,
    },
    "HUBSPOT_READ_CONTACTS": {
        "provider": "hubspot",
        "label": "Read contacts",
        "description": "Retrieve HubSpot contact records.",
        "user_action_id": "hubspot.read.contacts",
        "ticket_assistant": False,
    },
    "HUBSPOT_GET_DEAL": {
        "provider": "hubspot",
        "label": "Get deal",
        "description": "Retrieve a HubSpot deal.",
        "user_action_id": "hubspot.get.deal",
        "ticket_assistant": False,
    },
    "HUBSPOT_GET_DEALS": {
        "provider": "hubspot",
        "label": "Get deals",
        "description": "Retrieve HubSpot deals.",
        "user_action_id": "hubspot.get.deals",
        "ticket_assistant": False,
    },
    "HUBSPOT_LIST_DEALS": {
        "provider": "hubspot",
        "label": "List deals",
        "description": "List HubSpot deals.",
        "user_action_id": "hubspot.list.deals",
        "ticket_assistant": False,
    },
    "HUBSPOT_SEARCH_DEALS": {
        "provider": "hubspot",
        "label": "Search deals",
        "description": "Search HubSpot deals.",
        "user_action_id": "hubspot.search.deals",
        "ticket_assistant": False,
    },
    "HUBSPOT_BATCH_READ_COMPANIES_BY_PROPERTIES": {
        "provider": "hubspot",
        "label": "Read companies by properties",
        "description": "Batch-read HubSpot companies by properties.",
        "user_action_id": "hubspot.batch.read.companies.by.properties",
        "ticket_assistant": False,
    },
    "HUBSPOT_RETRIEVE_OWNERS": {
        "provider": "hubspot",
        "label": "Retrieve owners",
        "description": "Retrieve HubSpot account owners.",
        "user_action_id": "hubspot.retrieve.owners",
        "ticket_assistant": False,
    },
    "HUBSPOT_RETRIEVE_ALL_OBJECT_SCHEMAS": {
        "provider": "hubspot",
        "label": "Retrieve object schemas",
        "description": "Retrieve available HubSpot CRM object schemas.",
        "user_action_id": "hubspot.retrieve.all.object.schemas",
        "ticket_assistant": False,
    },
    "HUBSPOT_RETRIEVE_OBJECT_SCHEMA": {
        "provider": "hubspot",
        "label": "Retrieve object schema",
        "description": "Retrieve a HubSpot CRM object schema.",
        "user_action_id": "hubspot.retrieve.object.schema",
        "ticket_assistant": False,
    },
    "HUBSPOT_RETRIEVE_ALL_PIPELINES_FOR_SPECIFIED_OBJECT_TYPE": {
        "provider": "hubspot",
        "label": "Retrieve ticket pipelines",
        "description": "Retrieve pipelines and stages for a HubSpot CRM object type.",
        "user_action_id": "hubspot.retrieve.ticket.pipelines",
        "ticket_assistant": False,
    },
    # Ticket actions for Inbox sync and Ticket Assistant.
    "HUBSPOT_SEARCH_TICKETS": {
        "provider": "hubspot",
        "label": "Search tickets",
        "description": "Search HubSpot support tickets.",
        "user_action_id": "hubspot.find_tickets",
        "ticket_assistant": True,
    },
    "HUBSPOT_GET_TICKET": {
        "provider": "hubspot",
        "label": "Get ticket",
        "description": "Retrieve a HubSpot support ticket by ID.",
        "user_action_id": "hubspot.get.ticket",
        "ticket_assistant": False,
    },
    "HUBSPOT_GET_TICKETS": {
        "provider": "hubspot",
        "label": "Get tickets",
        "description": "Retrieve HubSpot support tickets.",
        "user_action_id": "hubspot.get.tickets",
        "ticket_assistant": False,
    },
    "HUBSPOT_LIST_TICKETS": {
        "provider": "hubspot",
        "label": "List tickets",
        "description": "List HubSpot support tickets.",
        "user_action_id": "hubspot.list.tickets",
        "ticket_assistant": False,
    },
    "HUBSPOT_CREATE_TICKET": {
        "provider": "hubspot",
        "label": "Create ticket",
        "description": "Create a HubSpot support ticket after approval.",
        "user_action_id": "hubspot.create_ticket",
        "ticket_assistant": True,
    },
    "HUBSPOT_UPDATE_TICKET": {
        "provider": "hubspot",
        "label": "Update ticket",
        "description": "Update a HubSpot support ticket after approval.",
        "user_action_id": "hubspot.update_ticket",
        "ticket_assistant": True,
    },
    "HUBSPOT_CREATE_NOTE": {
        "provider": "hubspot",
        "label": "Add internal ticket note",
        "description": "Create an internal CRM note associated with a HubSpot ticket. Never use this action to send a customer-facing reply.",
        "user_action_id": "hubspot.add_internal_ticket_note",
        "ticket_assistant": True,
    },
}


def catalog_action(name: str, provider: str | None = None) -> dict[str, object] | None:
    """Return a reviewed product action; unknown Composio actions stay hidden."""
    action = ACTION_CATALOG.get(str(name or "").strip().upper())
    if action is None or (provider is not None and action["provider"] != provider):
        return None
    return action


PROVIDER_ACTION_PREFIXES: dict[str, str] = {
    provider: provider.upper() for provider in PROVIDERS
}
READ_VERBS = (
    "SEARCH",
    "LIST",
    "GET",
    "FETCH",
    "READ",
    "FIND",
    "DOWNLOAD",
    "QUERY",
    "LOOKUP",
    "RETRIEVE",
    "VIEW",
    "COUNT",
    "CHECK",
    "DESCRIBE",
    "ENUMERATE",
    "PULL",
    "LOAD",
    "EXPORT",
    "BATCH_GET",
    "BATCH_READ",
    "BATCH_LIST",
    "BATCH_SEARCH",
)
WRITE_VERBS = (
    "CREATE",
    "UPDATE",
    "INSERT",
    "APPEND",
    "UPLOAD",
    "MOVE",
    "MODIFY",
    "WRITE",
    "SEND",
    "REPLY",
    "FORWARD",
    "POST",
    "ADD",
    "ASSIGN",
    "COMPLETE",
    "CLOSE",
    "RESOLVE",
    "TRANSITION",
    "COMMENT",
    "MARK",
    "PIN",
    "SNOOZE",
    "DRAFT",
    "ATTACH",
    "SUBMIT",
    "REOPEN",
    "EDIT",
    "BATCH_CREATE",
    "BATCH_UPDATE",
    "BATCH_APPEND",
    "BATCH_SEND",
)
DENIED_ACTION_TOKENS = (
    "DELETE",
    "TRASH",
    "REMOVE",
    "PERMANENT",
    "DESTROY",
    "PURGE",
    "ARCHIVE",
    "SHARE",
    "PERMISSION",
    "GRANT",
    "REVOKE",
    "INVITE",
    "DEACTIVATE",
    "DISABLE",
)


def _normalise_tool_name(name: str) -> str:
    return re.sub(r"[^A-Z0-9_]", "", str(name).upper())


def provider_for_tool_name(name: str) -> str | None:
    """Return the configured provider whose action prefix matches the name."""
    slug = _normalise_tool_name(name)
    matches = [
        provider
        for provider, prefix in PROVIDER_ACTION_PREFIXES.items()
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
    if detected_provider is None or (
        provider is not None and provider != detected_provider
    ):
        return None

    action = slug[len(PROVIDER_ACTION_PREFIXES[detected_provider]) + 1 :]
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
        (("send", "email"), "gmail_send"),
        (("send", "mail"), "gmail_send"),
        (("draft", "email"), "gmail_draft"),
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
        if all(
            re.search(r"\b" + re.escape(phrase) + r"\b", text) for phrase in phrases
        ):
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
        }
    return {
        "allowlisted": True,
        "capability": selected.key,
        "provider": selected.provider,
        "operation": selected.operation,
        "access": selected.access,
        "requires_approval": selected.requires_approval,
    }