# Reshaping Changelog

This archive contains the **backend** only. It does not contain the Next.js frontend, so frontend screens/components were not edited or wired in this package.

## Added

- `app/api/dashboard.py` — authenticated dashboard summary using persisted per-user ticket counts, seven-day incoming volume, category distribution, and recent activity. It deliberately omits unmeasured average response-time and auto-resolution metrics.
- `tests/test_schema_sync_safety.py` — verifies development schema reset requires explicit confirmation.
- `docs/FILE_CHANGELOG.md` — this change inventory.

## Changed

- `app/api/routes.py` — registers the dashboard API router.
- `app/api/tickets.py` — ticket inbox supports status, priority, category, source, and text-search filters while retaining pagination and user scoping.
- `app/agents/support_resolution/graph.py` — ticket retrieval gathers eligible candidates across the user's conversations and reranks the combined candidate set using the existing deterministic reranker instead of taking the first results from an arbitrary conversation order. Execution trace records candidate count and retrieval methods.
- `app/services/ticket_ingestion.py` — adds reporting, shipping, and order category signals and recognizes same-day deadline phrases for higher priority.
- `app/db/schema_sync.py` — implements the previously referenced development reset helper with explicit confirmation and a production-environment guard. It leaves Alembic revision history untouched.
- `scripts/reset_dev_schema.py` — requires `--confirm` before destructive reset.
- `tests/test_integration_auth.py` — updates a stale HMAC-signature test to match the current client-ID/client-secret webhook authentication contract.
- `tests/test_triage_agent.py` — covers reporting-ticket classification and same-day deadline priority.
- `README.md` — documents the support-focused product, current agents, APIs, data boundaries, retrieval flow, dashboard metrics, and schema workflows.
- `docs/PROJECT_SPEC.md` — replaces retired Data Analyst/GitHub scope with the current architecture.
- `docs/AGENTIC_SUPPORT_WORKFLOW.md` — documents the actual ticket graph and the RAG/operational-data boundary.
- `docs/SUPPORT_TRIAGE_MVP.md` — aligns the support MVP documentation with the current retrieval and review implementation.
- `docs/IMPLEMENTATION_STATUS.md` — distinguishes implemented code from outstanding end-to-end verification and benchmarks.
- `docs/DECISIONS.md` — records current architecture decisions.
- `docs/README.md` — updates the documentation index and code map.
- `docs/BACKEND_API_TEST_RUNBOOK.md` — removes the retired Data Analyst test plan and adds support/RAG/dashboard acceptance checks.
- `docs/DB_SCHEMA_MIGRATION.md` — documents the guarded development reset command.

## Removed

- `app/services/chat_service_old.py` — unreferenced legacy implementation with retired Data Analyst behavior. The active API uses `app/services/chat_service.py`.
- `secrets.readme.md` — excluded because it contained a raw integration client secret. If that credential was ever active or shared, rotate/revoke it in the running application.

## Verification performed for this archive

- Python syntax compilation passed with `python -m compileall -q app tools scripts`.
- AST parsing passed for Python files during review.
- The full pytest suite could not be run in the review container because required dependencies were absent (`langchain_core`, `slowapi`, `openai`, and `langchain_chroma`). Install project dependencies in the project's Python 3.11 virtual environment and run `pytest -q` before treating the changes as fully tested.
- Real PostgreSQL, object storage, OpenAI, Tavily, and Composio integration tests were not run here.
