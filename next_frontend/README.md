# AI Workspace Copilot — Frontend

Frontend documentation for the Next.js application. The frontend is the support team's workspace for monitoring tickets, reviewing AI-generated drafts, managing company knowledge, chatting with workspace knowledge, viewing automation runs and configuring integrations.

This README is based on the supplied UI screenshots and the known application architecture. The frontend source tree was not included in the backend ZIP used for this documentation handoff. Therefore, route names, component names, hooks and exact API wiring must be verified against the actual Next.js source before implementation changes.

For system architecture and backend truth, see the [root README](../README.md) and [backend README](../python_backend/README.md).

## 1. Frontend stack and conventions

The project UI is built with:

- Next.js App Router
- React and TypeScript
- Tailwind CSS
- shadcn/ui
- Reusable application layouts, navigation and form/table components

Styling convention:

- Keep `globals.css` limited to Tailwind setup, theme variables/design tokens, global typography/font setup and truly shared base styles.
- Implement page- and component-specific layout, styling and responsive behavior in TSX with Tailwind utilities.
- Prefer shadcn/ui components where appropriate.
- Avoid adding custom CSS when Tailwind or shadcn/ui can handle the requirement.
- Preserve the existing visual system and responsive behavior when integrating APIs.

The supplied screenshots show a support workspace layout with a persistent left navigation, top header/search, workspace selector, user menu, page content and status-oriented cards/tables.

## 2. Main navigation and pages

The screenshots show these primary navigation destinations:

| Area | Purpose | Expected live data |
|---|---|---|
| Overview | Workspace snapshot and operational metrics | Dashboard summary API |
| Inbox | Ticket queue, filters, search and pagination | Ticket list API |
| Ticket detail | Customer request, triage, draft, review actions and evidence | Ticket detail API |
| Knowledge Base | Company document/URL sources and ingestion state | Files/knowledge APIs |
| Chat Assistant | Conversational workspace knowledge and retrieved passages | Conversations/chat APIs |
| Automations | Ticket workflow runs and stage-by-stage progress | Dedicated workflow-run API (not yet implemented) |
| Connections | Webhook ticket source, support inbox and AI tool OAuth connections | Integrations/connectors APIs |
| Settings | Application/workspace settings | Verify available backend endpoints before wiring |

### Overview

The dashboard should display only metrics returned by the backend. The current dashboard summary endpoint returns ticket counts, a seven-day incoming-ticket series, counts by category and recent ticket activity.

Do not invent metrics such as average response time or auto-resolution rate: the backend README explicitly notes that the current schema does not record reliable timestamps/outcomes for those measurements.

### Inbox

The supplied inbox design includes:

- Total ticket count
- Awaiting-review count
- Open-ticket count
- Search by subject, customer or ticket ID
- Status, priority, category and source filters
- Ticket rows with subject, customer, category, priority, status, source and received time
- Pagination

Use the backend ticket-list endpoint and its supported query parameters: `limit`, `offset`, `status`, `priority`, `category`, `source` and `search`. Keep counts consistent with the authenticated user's records.

### Ticket detail

The supplied detail screen contains:

- Original customer message and sender details
- Triage summary: category, priority, confidence, detected signals and recommended action
- Suggested response and draft status
- Review actions: approve for manual send, edit reply and reject
- Escalate and mark-resolved actions
- Ticket metadata and customer history
- Retrieved knowledge passages with source, excerpt, relevance and page/section metadata

The UI must distinguish the following actions:

- **Approve:** records approval for a human to send manually. It does not send the email.
- **Edit:** submits the edited draft through the review API.
- **Reject:** records rejection and returns the ticket to an open state.
- **Escalate:** records escalation and updates ticket status.
- **Mark resolved:** records the resolve decision and updates ticket status.

Do not imply that an email was sent merely because approval succeeded. The detail screen in the supplied screenshot explicitly communicates that sending is a separate manual step.

The screenshots also show a note that some page actions update local prototype state only and are not persisted. Replace such prototype behavior with API calls and clear loading/error/success states when integrating the backend.

### Knowledge Base

The supplied design shows:

- Total sources, indexed sources and sources needing attention
- A visual ingestion sequence: extract content → chunk text → generate embeddings → index for retrieval
- File upload/drop zone
- URL connection action
- Knowledge source table with type, added date, status and actions
- Retry action for failed ingestion
- A note that ticket records remain separate from knowledge sources

Connect these controls to the actual file/ingestion APIs. Display server-reported status; do not show a source as indexed until ingestion has completed. Preserve the distinction between company knowledge and conversation-specific files.

### Chat Assistant

The supplied design shows:

- Conversation history and new-conversation action
- Knowledge Assistant conversation area
- Suggested starter questions
- Conversation file attachment area
- Retrieved passages panel
- Company Knowledge scope indicator

Use the conversations and chat APIs. Background chat executions are persisted and may continue after the browser closes; the UI should retrieve execution status/results rather than assume a request completes synchronously. Display citations and retrieved evidence returned by the backend.

### Automations

The supplied screen defines six workflow stages:

1. Ticket received
2. Triage
3. Knowledge retrieval
4. Draft generation
5. Human review
6. Outcome recorded

Each recent run should show a ticket reference, run ID, start time, overall state and an expandable stage timeline. Stage rows should show status, details and timestamps. The visual states in the screenshot include completed, awaiting review, pending and failed.

**Backend integration gap:** the backend currently stores a support-resolution trace in `SupportTicket.resolution`, but does not expose a dedicated ticket automation-run/stage history API. `AgentExecution` is for chat, not ticket automation. Until the dedicated backend contract is implemented, the UI's demo runs must be clearly identified as demo data and must not be presented as real ticket executions.

The screenshot shows a Create rule control, but the backend does not implement automation rule management. Keep this action hidden or disabled with an explicit explanation until rule creation exists.

### Connections

The supplied screen intentionally separates two connection types:

**Ticket sources**
- Webhook: external systems submit tickets using a client ID and secret.
- Support inbox: a configured support mailbox connected to Gmail/Google Workspace through Composio.

**AI tool connections**
- Gmail
- Google Drive
- Google Sheets
- Other providers supported by the backend connector registry

A support-inbound Gmail connection is not the same as a general Gmail AI-tool connection. The UI should make this distinction explicit and show connection status based on backend-confirmed state.

The screenshots show webhook secret masking, regenerate/revoke controls, support mailbox status and last sync, plus tool connection cards. Secrets should be shown only at creation/rotation time if the backend follows that one-time display contract; never expose stored secrets again.

### Settings

The screenshot set does not establish the complete settings functionality or its backend API contract. Inspect the actual frontend and backend before wiring settings controls. Do not invent persistence endpoints.

## 3. API integration conventions

The backend is mounted at `/api/v1`. The frontend should:

- Use the configured backend base URL; do not hard-code localhost in production.
- Send session cookies with requests (`credentials: "include"` where using `fetch`).
- Obtain and send the CSRF token for state-changing requests according to the backend's current CSRF implementation.
- Handle HTTP status codes and validation errors explicitly.
- Treat 401 as an authentication/session state, not as an empty dataset.
- Use server data as the source of truth; do not maintain separate mock state after successful persistence.
- Show loading, empty, error, retry and success states.
- Avoid exposing provider credentials or webhook secrets in client logs.
- Keep ticket, file, conversation and connection data scoped to the authenticated user.

Useful backend routes are documented in `python_backend/README.md` and the live OpenAPI schema at `/docs`.

## 4. Workflow behavior the UI must preserve

### Current agreed support policy

- Incoming eligible emails/webhooks create tickets.
- The backend triages tickets and prepares a response draft through the Support Resolution workflow.
- Human review remains required under the initial policy.
- Approval is not an automatic send.
- The reviewer can approve, edit, reject, escalate or resolve using the review API.
- Automatic review bypass is not enabled.

### Planned automated ingestion-to-resolution path

The intended next backend integration is:

```text
New email
   → classify
   → persist ticket
   → mark email read after durable success
   → enqueue support-resolution task
   → retrieve evidence and draft response
   → await human review
   → reviewer decision
   → record final outcome
```

The current backend does not yet implement the mark-as-read step or automatic resolution dispatch from email ingestion. Do not display these as completed stages until those changes are implemented and verified.

## 5. UI state model recommendations

Use backend state rather than inferring status from the presence of a draft:

- Ticket lifecycle status: use the ticket `status` returned by the API.
- Draft execution status: use `ticket.resolution.execution_status` and `draft_status`.
- Review state: use `ticket.resolution.review_status` and `review_decision`.
- Workflow stage history: use the future dedicated workflow-run/stage API once implemented.

For the future Automations API, the UI needs at least:

- Run ID and ticket ID
- Ticket display identifier and subject
- Overall status
- Started, updated and completed timestamps
- Ordered stage records with stage key, label, status, start/end timestamps, details and error information
- Review-required flag and final reviewer decision

Do not treat a business outcome such as rejected or escalated as an infrastructure exception. Technical failures should be represented separately.

## 6. Prototype-to-production checklist

- [ ] Replace demo inbox/dashboard data with authenticated API data.
- [ ] Wire ticket search, filters and pagination to query parameters.
- [ ] Wire ticket detail and review actions to backend endpoints.
- [ ] Ensure approval copy states that sending is separate.
- [ ] Wire knowledge upload, URL ingestion, retry and source listing.
- [ ] Wire conversations, background chat execution status and citations.
- [ ] Wire support mailbox configuration and provider connection status.
- [ ] Replace Automations demo runs with persisted workflow-run data after backend support is added.
- [ ] Remove or disable Create rule until rule management exists.
- [ ] Add consistent loading, empty, error, retry and success states.
- [ ] Verify responsive layouts, keyboard interaction and accessibility.
- [ ] Verify all mutations include the required session and CSRF handling.

## 7. Documentation maintenance

Update this README when page structure, frontend behavior, API integration, design conventions or prototype/live status changes. Update the root README when a change affects cross-component architecture or product policy.
