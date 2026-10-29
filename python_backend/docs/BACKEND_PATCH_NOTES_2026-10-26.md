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
  - Exposes only allowlisted read-only tools and no longer depends on task records.
- The task-based approval subsystem described in the original patch has since been removed. External write actions are disabled.
- `tests/test_schema_sync_safety.py`
  - Tests missing confirmation and non-development environment rejection.
- `tests/test_agent_capabilities.py`
  - Covers read-only tool exposure and model initialization failure reporting.

## Safety behavior

- Write tools are not discovered, bound, or executed.
- Tool discovery fails closed on duplicate action names across accounts.
- `reset_dev_schema.py --confirm` is allowed only when `ENVIRONMENT` is one of `development`, `dev`, `local`, or `test`. It is destructive; use only on a disposable database.

## Validation

- `python -m compileall -q app scripts tests`: passed.
- `pytest -q tests/test_schema_sync_safety.py tests/test_agent_capabilities.py`: 8 passed, 1 failed at import because the inspection environment does not have `langchain_core` installed. This is an environment/dependency failure; the failing test has not been demonstrated to fail with the project's complete dependency set.
- No live PostgreSQL or Composio calls were performed. End-to-end integration remains to be tested in the project's configured virtual environment.
