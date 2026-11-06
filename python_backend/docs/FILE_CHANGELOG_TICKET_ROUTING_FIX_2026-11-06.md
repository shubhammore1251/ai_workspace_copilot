# Ticket investigation routing fix — 2026-11-06

## Problem

Chat requests containing external ticket identifiers such as `E2E-REGRESSION-REFUND-001` were not resolved by the supervisor's deterministic ticket lookup. The external-ID parser only accepted a single `PREFIX-NUMBER` pattern. When lookup failed, the request entered the general supervisor classifier, where the evidence-first rule routed it to the Knowledge Agent.

## Changes

- Parse multi-segment external ticket identifiers after explicit `ticket`/`case` labels.
- Keep external-ID lookup scoped to the current user's tickets and existing `source_metadata` identifiers.
- Emit an explicit `ticket_investigation` routing event when a referenced ticket is resolved, recording that the general Knowledge Agent route was bypassed.
- Add regression tests for `E2E-REGRESSION-REFUND-001`-style identifiers and deterministic ticket-investigation routing.

## Intended behavior

An explicit ticket reference plus an investigative question is resolved before the general Supervisor/Knowledge route. PostgreSQL ticket facts are primary. The Knowledge Agent is invoked only inside ticket investigation when the user's question requires policy or other supporting knowledge. Resolution commands such as drafting or resolving a ticket continue to use the existing support-resolution workflow.

## Follow-up hardening — 2026-11-06

A UI retest resolved one multi-segment external ticket identifier but failed to investigate another. The lookup previously depended on `SupportTicket.source_metadata`, even though external identifiers can also be retained in triage metadata and the ingestion pipeline records a durable `IntegrationEvent` mapping.

The lookup now:

- Resolves external IDs through `IntegrationEvent.external_id` joined to the linked `SupportTicket`, with both records scoped to the authenticated user.
- Falls back to scanning recognized identifier fields in both `source_metadata` and `triage` for legacy records.
- Keeps the existing explicit-reference parser and current-message precedence.
- Adds regression coverage for triage-only metadata and the integration-event mapping.

The uploaded UI transcript does not expose the database row or execution trace for `E2E-REGRESSION-REFUND-001`, so the exact storage path for that specific ticket cannot be confirmed from the transcript alone. This change covers the missing lookup paths found in the implementation; verify against the live database after deploying.
