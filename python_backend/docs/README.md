# Backend Documentation Index

- [`../README.md`](../README.md) — setup, product scope, APIs, and end-to-end workflows.
- [`PROJECT_SPEC.md`](PROJECT_SPEC.md) — current product and architecture specification.
- [`IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md) — implemented capabilities and remaining verification.
- [`DECISIONS.md`](DECISIONS.md) — durable architecture decisions.
- [`AGENTIC_SUPPORT_WORKFLOW.md`](AGENTIC_SUPPORT_WORKFLOW.md) — ticket resolution, RAG boundaries, review decisions, and API sequence.
- [`DB_SCHEMA_MIGRATION.md`](DB_SCHEMA_MIGRATION.md) — Alembic, development schema synchronization, and safe development reset.
- [`BACKEND_API_TEST_RUNBOOK.md`](BACKEND_API_TEST_RUNBOOK.md) — authenticated API smoke-test checklist.
- [`COMPOSIO_TOOLKIT_GUIDE.md`](COMPOSIO_TOOLKIT_GUIDE.md) — adding supported connected-tool capabilities.
- [`HUBSPOT_TICKET_SYNC.md`](HUBSPOT_TICKET_SYNC.md) — manual HubSpot ticket import into the Inbox.

## Code map

| Area | Main files |
|---|---|
| API startup and routing | `app/main.py`, `app/api/routes.py` |
| Dashboard | `app/api/dashboard.py` |
| Authentication/security | `app/api/auth.py`, `app/api/dependencies.py`, `app/core/security.py` |
| Tickets and integrations | `app/api/tickets.py`, `app/api/integrations.py`, `app/services/external_ticket_ingestion.py` |
| Supervisor | `app/agents/supervisor/` |
| Knowledge Agent | `app/agents/knowledge/`, `app/services/retrieval_service.py` |
| Triage and resolution | `app/agents/triage/`, `app/agents/support_resolution/graph.py` |
| File ingestion/storage | `app/api/files.py`, `app/services/document_ingestion.py`, `app/services/b2_storage.py` |
| Retrieval methods | `app/services/retrieval/`, `app/services/retrieval_service.py` |
| Connected integration reads | `app/agents/tools_agent/`, `app/services/composio_tool_service.py` |
| Models and schema tools | `app/models/`, `alembic/`, `app/db/schema_sync.py`, `scripts/sync_dev_schema.py`, `scripts/reset_dev_schema.py` |

## Verification gate

Install dependencies in the Python 3.11 virtual environment, run `python -m compileall -q app tools scripts`, then `pytest -q`. Follow with authenticated PostgreSQL and provider-backed smoke tests. The code being present is not proof that an external provider is configured or that a business metric improved.