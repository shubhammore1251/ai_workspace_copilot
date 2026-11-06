# Ticket investigation update — 2026-11-06

## Changed
- `app/agents/supervisor/graph.py`
  - Added an allowlisted compact ticket context builder.
  - Removed raw triage/resolution JSON from the investigation prompt.
  - Added deterministic policy-retrieval gating so simple ticket status/history questions do not invoke knowledge retrieval.
  - Focused knowledge retrieval on the actual question and ticket issue.
  - Reduced evidence and prompt budgets.
  - Updated answer instructions for concise, conversational, ticket-first reasoning and relevant inline citations.
- `tests/test_chat_ticket_investigation.py`
  - Added checks that retrieval diagnostics and large JSON fields are excluded from LLM context.
  - Added checks for question-driven policy retrieval.
- `docs/CHAT_TICKET_INVESTIGATION.md`
  - Documented context and retrieval rules and the remaining JSONB migration.

## Verification
- `py_compile` passed for the modified Python module and test module.
- Pytest could not execute in this runtime because `langgraph` is not installed. The test command failed during imports, before test assertions ran.

## Not included
- No database schema migration has been applied yet. The legacy triage/resolution JSONB columns remain the compatibility source until normalized tables and dual-write/read paths are implemented and regression-tested.
