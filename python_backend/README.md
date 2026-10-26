# AI Workspace Copilot — Backend

FastAPI backend for a support-focused AI workspace. The primary workflow is to ingest company knowledge, accept support tickets, triage them, retrieve relevant internal evidence, draft a response, and leave customer-facing actions under human control.

## Product scope

**Primary use case:** help a support team handle incoming requests consistently by combining explainable triage, customer/ticket context, hybrid knowledge retrieval, response drafting, and human review.

Current components:

- **Supervisor (LangGraph):** routes normal chat/task requests and enters the dedicated support-resolution graph for ticket resolution.
- **Knowledge Agent:** searches owner-scoped indexed workspace content and can use configured web search or read a supplied public URL.
- **Triage Agent:** deterministic, explainable ticket classification and priority/action recommendations.
- **Support Resolution workflow:** loads customer history, checks likely duplicates, retrieves relevant knowledge, optionally invokes tools only when the operator explicitly supplies a tool query, drafts a response, and stops at human review.
- **Tools & Actions:** uses connected services through the existing allowlisted integration path. External writes are persisted as approval tasks before execution.
- **Human review:** supports approve, edit, reject, escalate, and resolve decisions. Approving a ticket marks it approved for manual send; this endpoint does not send email.

The retired Data Analyst and GitHub/repository agent workflows are not part of the current product scope. CSV/XLSX files may be ingested as supported knowledge sources, but a dedicated Data Analyst agent is not implemented.

## Stack

- Python 3.11+, FastAPI, Pydantic, SQLAlchemy 2.x
- PostgreSQL for users, sessions, conversations, files, tasks, integration events, and support tickets
- Backblaze B2 for original uploaded files when configured
- Chroma for dense vectors and SQLite FTS5/BM25 for lexical retrieval
- LangGraph for bounded orchestration
- OpenAI embeddings and generation when configured; Tavily for optional public web search
- Session-based authentication with HttpOnly session cookies, CSRF protection, and database-backed session revocation; no JWT

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
cp .env.example .env  # if supplied by your local environment; otherwise create .env manually
```

Set `DATABASE_URL` and the required secrets in `.env`. Optional capabilities require their corresponding provider credentials. Do not commit `.env` or production secrets.

## Run the API

```bash
uvicorn app.main:app --reload
```

- Health: <http://127.0.0.1:8000/api/v1/health>
- OpenAPI: <http://127.0.0.1:8000/docs>
- Dashboard summary: `GET /api/v1/dashboard/summary`

## End-to-end flows

### 1. Knowledge ingestion and chat

1. The authenticated user uploads a supported file through `/api/v1/files` and explicitly starts ingestion when required.
2. Ingestion extracts content, chunks eligible text, creates embeddings, and indexes it for retrieval. File metadata and ownership remain in PostgreSQL; originals are stored in configured object storage.
3. Chat requests enter the Supervisor and route to the Knowledge Agent when workspace knowledge is needed.
4. Retrieval filters to active, completed files owned by the user and the requested conversation, then runs vector retrieval + BM25 + reciprocal-rank fusion + lightweight reranking + bounded context assembly.
5. The Knowledge Agent may add configured web search or public-URL evidence when the request calls for it.

### 2. Support ticket resolution

1. Tickets arrive through the authenticated ticket API or the client-ID/client-secret webhook. External events are idempotently recorded.
2. The ticket is stored in PostgreSQL. Ticket subject/body, customer details, source, status, triage and draft are operational records—not automatically added to the RAG index.
3. Triage classifies the ticket and recommends an action. Customer history and duplicate checks use database queries.
4. The Supervisor routes resolution into the Support Resolution graph.
5. The graph searches the user's active, completed workspace documents across conversations, combines the per-conversation candidates, and applies the shared lightweight reranker to produce evidence for the draft.
6. The resolution step generates a response or deterministic safe fallback. Evidence/source metadata and an execution trace are stored with the resolution.
7. Human review records approve/edit/reject/escalate/resolve. Approval is for manual sending only; no customer email is sent by this workflow.

### 3. Dashboard

`GET /api/v1/dashboard/summary` returns per-user ticket counts, a seven-day incoming-ticket series, ticket counts by category, and recent ticket activity. It deliberately does not return average response time or auto-resolution rate because the current schema does not record reliable first-response/resolution timestamps or an automated-resolution outcome. Do not display invented performance metrics as real data.

## Important API routes

| Capability | Route |
|---|---|
| Auth | `/api/v1/auth/*` |
| Dashboard | `GET /api/v1/dashboard/summary` |
| Tickets list/create/detail | `/api/v1/tickets` and `/api/v1/tickets/{ticket_id}` |
| Generate support draft | `POST /api/v1/tickets/{ticket_id}/resolve` |
| Review support draft | `POST /api/v1/tickets/{ticket_id}/review?decision=...` |
| External webhook credentials | `/api/v1/integrations/credentials` |
| Ticket webhook | `POST /api/v1/integrations/webhooks/tickets` |
| Files / ingestion | `/api/v1/files/*` |
| Conversations / chat | `/api/v1/conversations/*` |
| Tasks / approval-gated tool actions | `/api/v1/tasks/*` |

Ticket listing supports `limit`, `offset`, `status`, `priority`, `category`, `source`, and `search` query parameters. All ticket queries are scoped to the authenticated user.

## Database schema workflows

The project retains both workflows:

- **Alembic:** versioned migrations for reviewed/production-oriented schema history.
- **Development schema synchronizer:** compares registered SQLAlchemy models with PostgreSQL without creating Alembic revisions. Preview first:

  ```bash
  python -m scripts.sync_dev_schema
  python -m scripts.sync_dev_schema --apply
  ```

  Destructive changes require an explicit additional flag after reviewing the plan:

  ```bash
  python -m scripts.sync_dev_schema --apply --allow-destructive
  ```

- **Development-only reset:** destructively drops and recreates registered model tables, does not modify Alembic history, and requires explicit confirmation:

  ```bash
  python -m scripts.reset_dev_schema --confirm
  ```

Only use reset against a disposable development database. See `docs/DB_SCHEMA_MIGRATION.md`.

## Tests and verification

```bash
pytest -q
python -m compileall -q app tools scripts
```

Run these in the project's Python 3.11 virtual environment after installing `.[dev]`. Provider-backed smoke tests require correctly configured PostgreSQL, storage, OpenAI, web-search, or connected-tool credentials. A passing syntax compilation is not evidence that external integrations work end to end.

## Current measurement boundary

The code implements hybrid retrieval and a support-review workflow, but no benchmark results are asserted here. Evaluate vector-only, BM25-only, hybrid RRF, and hybrid plus reranking against a fixed set of questions with known relevant passages. Measure Recall@k/MRR or nDCG, p50/p95 retrieval latency, tokens/model calls, and support handling time against a measured manual baseline before claiming improvements.


To do:

add background task for tasks like indexing and agent heavy execution
