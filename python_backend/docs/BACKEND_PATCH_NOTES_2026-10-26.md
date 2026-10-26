# Backend patch notes — 2026-10-26

## Changed files

- `app/db/schema_sync.py`
  - Added `reset_schema(confirm=False)`.
  - Requires explicit confirmation and a development/test environment.
  - Supports PostgreSQL only and drops/recreates only tables registered in the imported SQLAlchemy model metadata.
  - The existing `sync_schema()` remains a separate dry-run-first operation.
- `app/services/composio_tool_service.py`
  - Hides tool names that are simultaneously available on multiple connected accounts rather than exposing ambiguous duplicate tool names to the LLM.
  - Added `resolve_unique_connection_id()` for role-aware, fail-closed account resolution.
  - Requires the persisted connected-account ID when executing a write action and verifies it still matches the eligible connection.
- `app/agents/tools_agent/agent.py`
  - Persists `connected_account_id` with write approval plans.
  - Returns a structured account-selection-required result instead of silently choosing when there are zero or multiple eligible write accounts.
- `app/services/task_service.py`
  - Refuses approved actions without a persisted connected-account ID and passes that ID to the execution service.
- `tests/test_schema_sync_safety.py`
  - Tests missing confirmation and non-development environment rejection.
- `tests/test_agent_capabilities.py`
  - Updated write-approval tests to assert account identity is persisted.

## Safety behavior

- Write tools are still not executed when first proposed; they are persisted for approval.
- Tool discovery now fails closed on duplicate action names across accounts. An account-selection UI/API is still required to let a user explicitly choose among multiple accounts.
- `reset_dev_schema.py --confirm` is allowed only when `ENVIRONMENT` is one of `development`, `dev`, `local`, or `test`. It is destructive; use only on a disposable database.

## Validation

- `python -m compileall -q app scripts tests`: passed.
- `pytest -q tests/test_schema_sync_safety.py tests/test_agent_capabilities.py`: 8 passed, 1 failed at import because the inspection environment does not have `langchain_core` installed. This is an environment/dependency failure; the failing test has not been demonstrated to fail with the project's complete dependency set.
- No live PostgreSQL or Composio calls were performed. End-to-end integration remains to be tested in the project's configured virtual environment.
