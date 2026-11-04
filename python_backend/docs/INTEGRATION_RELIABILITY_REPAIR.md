# Cross-provider integration reliability repair

## Scope
This repair hardens shared Composio tool execution and deterministic routing across Gmail, Outlook, Slack, Microsoft Teams, Trello, Jira, Notion, Google Drive, Google Sheets, Google Calendar, HubSpot, and Zendesk.

## Changes
- Expanded connected-account read detection to provider resources such as Slack messages, Trello cards, Jira issues, Notion pages, HubSpot contacts/deals, Zendesk tickets, Drive files, Sheets records, Calendar events, and Teams chats.
- Applied the same provider-aware read detection in supervisor routing and Tools Agent execution so explicit private-account reads do not fall through to general answers or public-web retrieval.
- Replaced serialized-string slicing with bounded recursive JSON normalization. Large provider results remain valid structured JSON and carry truncation markers rather than malformed partial JSON.
- Added `result_count` and `operation` metadata to completed Tools Agent results so supervisor execution diagnostics can report actual tool execution counts.
- Added regression coverage for supported-provider read detection and structured output truncation.

## Safety preserved
- Read operations remain user-account scoped.
- Writes remain pending approval; this agent does not execute them directly.
- Destructive and access-control actions remain excluded by the tool policy.
