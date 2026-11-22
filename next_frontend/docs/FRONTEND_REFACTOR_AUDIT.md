# Frontend Maintainability Audit and Refactor

## Scope

This pass continues from the previously tested frontend refactor archive. The refactor targets the remaining high-change areas while preserving the existing routes, API calls, payload shapes, state transitions, and user-facing behavior.

## Refactoring standards applied

- Keep JSX declarative: no immediately invoked functions or business-logic blocks embedded in JSX.
- Put event-handler logic in named functions outside JSX.
- Move repeated presentation and data-normalization logic into shared modules.
- Extract focused components for provider cards, knowledge-source rows, dashboard metrics, insight cards, automation badges, and provider-specific ticket actions.
- Keep page components responsible for orchestration rather than detailed presentation.
- Avoid backend, schema, and API-contract changes.

## Changes by area

### Ticket chat and action forms

- `src/components/tickets/ticket-intelligence-chat.tsx`
  - Moved pending-action callback factories, tool/action selection handlers, selected-email dialog handling, and action-completion refresh logic out of JSX.
  - `onCompleted` now references a named handler. It still refreshes the exact conversation returned by the enqueue response and waits for the matching structured action result/error before updating the UI.
- `src/components/tickets/tool-actions/ticket-chat-action-form.tsx`
  - Reduced the parent form to orchestration, state, execution, and draft-generation responsibilities.
  - Moved reusable input normalization and `ActionSelect` into `ticket-chat-action-form-primitives.tsx`.
  - Moved provider form rendering into `ticket-chat-action-fields.tsx` and `ticket-chat-action-provider-fields.tsx`.
  - Split the provider-specific UI into `GmailActionFields`, `SlackActionFields`, and `HubSpotActionFields`.
  - Moved draft-option, pipeline-stage, and search-option derivation out of JSX.
  - Preserved the transient AI draft response flow; no draft persistence or database behavior was introduced.
- `src/components/tickets/tool-actions/ticket-chat-action-fields.types.ts`
  - Shared typed state and handler contracts for the provider-specific form components.
- `src/components/tickets/tool-actions/ticket-tool-card.tsx`
  - Moved expand/collapse logic into a named handler.

### Automations

- `src/app/(workspace)/automations/page.tsx`
  - Extracted status/schema/presentation helpers to `src/lib/automations/automation-presentation-utils.ts`.
  - Extracted the reusable status badge to `src/components/automations/automation-badge.tsx`.
  - Moved form input, condition editing, rule update, approval, retry, and run-expansion handlers outside JSX.
  - Removed the inline action-configuration IIFE and moved its derived action/required-field values above the render.
- `src/components/automations/automation-rules-list.tsx`
  - Moved edit, toggle, delete, dialog, and condition handlers into named functions.

### Connections

- `src/app/(workspace)/connections/page.tsx`
  - Moved credential, mailbox, OAuth, and connection event logic into named handlers.
  - Moved provider filtering and connection matching into a derived view model.
  - Extracted provider cards into `src/components/connections/integration-provider-card.tsx`.
  - Extracted the shared connection status pill into `src/components/connections/connection-status-pill.tsx`.

### Ticket details and inbox

- `src/app/(workspace)/inbox/[ticketId]/page.tsx`
  - Replaced inline tab and sheet-resize callbacks with named handlers. Existing ticket/chat subcomponents and API flow remain intact.
- `src/app/(workspace)/inbox/page.tsx`
  - Moved search, filter, pagination, HubSpot sync, and retry handlers outside JSX.
- `src/components/ticket-table.tsx`
  - Moved row navigation and keyboard handling into named handlers.

### Insights and dashboard

- `src/app/(workspace)/insights/page.tsx`
  - Moved reusable metric, chart tooltip, evidence-link, and insight-card components into `src/components/insights/insight-components.tsx`.
  - Explicitly typed the category trend month collection.
- `src/app/(workspace)/dashboard/page.tsx`
  - Extracted `MetricCard` into `src/components/dashboard/dashboard-metric-card.tsx`.
  - Extracted dashboard formatting and status/presentation helpers into `src/lib/dashboard/dashboard-utils.ts`.

### Knowledge

- `src/app/(workspace)/knowledge/page.tsx`
  - Removed the obsolete commented-out page prototype. The active page remains the `KnowledgeSources` composition.
- `src/components/knowledge/knowledge-sources.tsx`
  - Extracted the source list row into `src/components/knowledge/knowledge-source-row.tsx`.
  - Moved upload limits, supported extensions, processing labels, source URL/name, and file-size helpers into `src/lib/knowledge/knowledge-source-utils.ts`.
  - Moved drag/drop, URL, retry, remove, and navigation handlers outside JSX.
- `src/components/onboarding/knowledge-onboarding.tsx`
  - Reused the shared knowledge-source constants and formatting helpers.
  - Moved upload, URL, retry, remove, and navigation handlers outside JSX.

### Small shared UI handlers

- `src/components/SourceCitations.tsx`
- `src/components/shared/theme-toggle.tsx`
- `src/components/layouts/auth-theme-toggle.tsx`
- `src/components/login-form.tsx`
- `src/components/reset-password-form.tsx`
- `src/components/signup-form.tsx`

These now use named event handlers for the affected controls.

## Validation performed

- Parsed/transpiled all **143** source `.ts` and `.tsx` files with the installed TypeScript compiler API: **0 syntax diagnostics**.
- Checked local `@/` and relative imports: no newly introduced unresolved local imports. The only unresolved entries from the lightweight checker are existing extension/style cases (`globals.css` and `.js` imports resolved by the project's bundler configuration).
- Scanned JSX expressions across the source tree: no immediately invoked callback/function expressions remain inside JSX.
- Scanned JSX event props: the audited application components no longer contain inline arrow-function event handlers. Remaining cases are confined to the React Hook Form render callback and low-level UI primitives (`sidebar` and `input-group`).
- Checked changed imports with a static usage scan: no unused imports detected in the audited files.
- ZIP integrity is checked after packaging.

## Validation limitations

The uploaded archive does not contain `node_modules`, and dependencies could not be installed in this environment. Therefore a real `next build`, project `tsc --noEmit`, ESLint run, and browser/runtime regression test could not be completed. The standalone `tsc` invocation reports missing React/Next/UI dependency declarations because packages are absent; those diagnostics are not a valid project type-check result.

## Regression checklist

Run these checks in the local development environment before merging:

1. Inbox: search, filters, page size, pagination, ticket lookup, HubSpot sync.
2. Ticket details: load, reply draft editing, approval/send/retry, ticket assistant sheet resizing.
3. Ticket chat: conversation switching, message rendering, citations, attachments, document Q&A, tool actions, pending approvals, AI revisions.
4. Gmail/Slack/HubSpot action forms: all existing fields, metadata loading, draft generation, submit behavior, and result rendering.
5. Automations: create/edit/toggle/delete rules, condition builder, approval/deny/retry, run expansion.
6. Connections: create/rotate/revoke API credentials, support mailbox CRUD, OAuth connect/reconnect/disconnect, status refresh.
7. Insights/dashboard: loading, empty/error states, period changes, charts, evidence links.
8. Knowledge: file upload, drag/drop, URL ingestion, retry/remove, processing progress, workspace limits, onboarding completion.
