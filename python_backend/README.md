# AI Workspace Copilot — Backend

FastAPI backend for AI Workspace Copilot, with session-based authentication, user-scoped file ingestion and retrieval, a LangGraph Supervisor, Knowledge and Tools agents, approval-gated external write actions, and a Support Triage & Resolution workflow.

## Setup

Requires Python 3.11+ and PostgreSQL.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Create `.env` locally (never commit secrets). Configure `DATABASE_URL`, `OPENAI_API_KEY`, and the settings needed for storage and optional integrations. See `app/core/config.py` for supported settings.

## Development database schema sync

The project uses its development schema synchronizer after SQLAlchemy model changes. Preview first:

```bash
python -m scripts.sync_dev_schema
```

Apply reviewed non-destructive changes:

```bash
python -m scripts.sync_dev_schema --apply
```

Apply intentionally approved destructive changes only after reviewing the plan:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

See [`docs/DB_SCHEMA_MIGRATION.md`](docs/DB_SCHEMA_MIGRATION.md) for details and examples. This workflow is for development; production schema changes require reviewed, versioned migrations.

## Run the API

```bash
uvicorn app.main:app --reload
```

- Health: <http://127.0.0.1:8000/api/v1/health>
- API docs: <http://127.0.0.1:8000/docs>

## Main workflows

- **Chat:** `app/services/chat_service.py` invokes `app/agents/supervisor/graph.py`, which routes requests to Knowledge, Tools & Actions, or General handling.
- **Knowledge:** owner- and conversation-scoped hybrid retrieval combines vector search, BM25, reciprocal-rank fusion, and reranking.
- **Tools & Actions:** supported read actions may execute; external write actions are persisted as tasks and require explicit approval before execution.
- **Support tickets:** `POST /api/v1/tickets` triages a ticket; `POST /api/v1/tickets/{ticket_id}/resolve` runs the bounded Support Resolution LangGraph workflow and saves a draft for human review; `POST /api/v1/tickets/{ticket_id}/review` records the review decision.

The current support-resolution graph does not yet retrieve knowledge-base evidence. It records this limitation and does not send customer messages or execute external actions.

## Tests

```bash
pytest -q
```

The test suite must be run in the configured virtual environment. See [`docs/BACKEND_API_TEST_RUNBOOK.md`](docs/BACKEND_API_TEST_RUNBOOK.md) for API verification and [`docs/SUPPORT_TRIAGE_MVP.md`](docs/SUPPORT_TRIAGE_MVP.md) for the support workflow and its current boundaries.


## Agentic support workflow

See [docs/AGENTIC_SUPPORT_WORKFLOW.md](docs/AGENTIC_SUPPORT_WORKFLOW.md) for the Supervisor-led support workflow, agents, API test sequence, evidence handling, and human-approval safeguards.



To do:

add background task for tasks like indexing and agent heavy execution
