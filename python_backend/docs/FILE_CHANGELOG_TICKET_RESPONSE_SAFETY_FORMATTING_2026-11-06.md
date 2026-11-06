# Ticket response safety and formatting fixes — 2026-11-06

## Changes

- Normalize literal escaped `\\n`, `\\r\\n`, and `\\r` sequences into actual line breaks before customer-response persistence.
- Remove a leading `Subject:` line from the customer-facing message and normalize existing greetings to avoid duplicated greetings.
- Reject customer-facing drafts that expose claim counts/auto-approval/manual-review logic or claim a refund was initiated/in progress/issued without verified execution evidence.
- Strengthen generation and refinement prompts: ticket counts are not claim counts; only the selected ticket may supply case facts; unverified refund actions must not be represented as completed or underway; conflicting tax/fee policy details must be omitted from the customer draft.
- Remove `tickets_seen` from the support-resolution LLM context so a ticket count cannot be misinterpreted as a claim count.
- Improve the deterministic fallback for missing-item tickets by asking only for the missing item's name/description, without claiming a refund has started.
- Add regression tests for escaped-newline normalization and rejection of unsupported claim-history/refund-action statements.

## Verification

- `python -m compileall -q app tests/test_chat_ticket_investigation.py` — passed.
- `pytest -q tests/test_chat_ticket_investigation.py -k 'customer_response_formatter or customer_response_quality'` — 2 passed.
- Full `tests/test_chat_ticket_investigation.py` could not run in this environment: `langgraph` and `langchain_core` are not installed. The failures occur during imports, before test execution.

## Scope

No frontend files were changed. Formatting is corrected at the backend response-normalization boundary, before the assistant message is persisted and returned. Existing support-resolution approval gates remain in place.
