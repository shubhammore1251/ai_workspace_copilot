# Ticket Investigation Latency Fix — 2026-11-06

## Changed

- `app/services/chat_service.py`
  - Detects the dedicated `ticket_investigation` workflow result using both the final agent and its explicit result marker.
  - Reuses the specialist agent's generated summary rather than invoking the generic final-answer LLM again.
  - Keeps only citation sources whose exact citation marker appears in the reused answer.
  - Skips the generic second-pass evidence-review LLM and web evidence retry for this workflow.
  - Leaves pending-action, general-agent, standard knowledge, and support-resolution behavior unchanged.
- `tests/test_chat_ticket_investigation.py`
  - Tests answer reuse, citation filtering, and rejection of an empty specialist answer.

## Verification

- `python -m compileall -q app tests` passed.
- Focused pytest collection was attempted but could not run in this environment because `langchain_core` is not installed (`ModuleNotFoundError`). No test-pass claim is made.
