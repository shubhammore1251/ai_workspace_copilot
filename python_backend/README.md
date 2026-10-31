# AI Workspace Copilot — Backend

FastAPI backend for a support-focused AI workspace. Its core responsibilities are authentication, company-knowledge ingestion and retrieval, conversations, support-ticket ingestion, triage, AI-assisted resolution drafting, human review, integrations and background execution.

This README describes the backend code in this directory. For the complete product architecture and cross-component workflow, see the [root README](../README.md).

## 1. Backend scope

### Implemented capabilities

- Session-based authentication with HttpOnly cookies, CSRF protection and database-backed session revocation. No JWT.
- Conversations, messages and persistent background chat executions.
- File upload, extraction, document ingestion and retrieval.
- Hybrid retrieval using Chroma dense vectors and SQLite FTS5/BM25, reciprocal-rank fusion, reranking and bounded context assembly.
- Supervisor-driven agent routing, Knowledge Agent, Triage Agent and Support Resolution workflow.
- Support-ticket API, webhook ingestion, idempotent external events, duplicate detection and triage.
- Support mailbox configuration and Composio Gmail `support_inbound` connections.
- Gmail unread polling through a Celery task scheduled by Celery Beat.
- Email classification and shared external-ticket ingestion.
- Resolution draft generation in a Celery worker and human review decisions.
- Composio connections for supported AI tools.

### Explicit limitations

- Gmail messages are **not yet marked read** by the email polling worker.
- Email ingestion does **not yet automatically enqueue resolution** after a ticket is committed. `POST /tickets/{ticket_id}/resolve` currently triggers draft generation.
- The support-resolution graph always reaches its human-review gate. Automatic review bypass is not enabled.
- Approval records approval for manual sending; it does not send an email.
- A dedicated persistent ticket workflow-run/stage model and Automations API are not present. Resolution traces are stored in the ticket's `resolution` JSON.
- `AgentExecution` represents background chat executions, not ticket automation runs.

## 2. Stack

- Python 3.11+
- FastAPI, Pydantic
- SQLAlchemy 2.x, PostgreSQL, Alembic
- Redis, Celery and Celery Beat
- LangGraph, LangChain
- OpenAI models/embeddings when configured
- Chroma and SQLite FTS5/BM25 retrieval
- Backblaze B2 for original file storage when configured
- Composio for connected external services
- Tavily for optional web search

## 3. Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Create `.env` from the environment-specific template if supplied, or configure the settings defined in `app/core/config.py`. At minimum, configure the PostgreSQL database and required application secrets. Redis is required by the API rate limiter and background-job infrastructure. Provider-backed features require their respective credentials.

Never commit `.env` or secrets.

## 4. Run services locally

Start PostgreSQL and Redis first. Then use separate terminals from this directory:

```bash
# Terminal 1 — FastAPI
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 — Celery worker
celery -A app.workers.celery_app.celery_app worker --loglevel=info

# Terminal 3 — Celery Beat
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

Useful URLs:

- Health: `http://127.0.0.1:8000/api/v1/health`
- OpenAPI: `http://127.0.0.1:8000/docs`

### Celery Beat schedule

`app/workers/celery_app.py` registers `awc.poll_support_mailboxes` in `beat_schedule`.

- Setting: `SUPPORT_EMAIL_POLL_INTERVAL_SECONDS`
- Default: `300` seconds (5 minutes)
- Minimum applied by Celery configuration: `60` seconds
- Task implementation: `poll_support_mailboxes_task` in `app/workers/tasks.py`
- Polling service: `poll_support_mailboxes` in `app/services/email_ingestion_worker.py`

Beat publishes the periodic task; a Celery worker must be running to consume and execute it. Run one active Beat scheduler for this schedule to avoid duplicate periodic dispatch.

Other registered worker tasks include background chat execution, support-ticket resolution and document ingestion.

## 5. Authentication and ownership

Authentication uses database-backed sessions, HttpOnly cookies and CSRF protection. Session revocation is persisted; JWT is not used.

Authenticated resources are scoped to the current user. Preserve ownership checks when adding endpoints, background jobs or integration operations. Do not assume that a UUID supplied by a client is sufficient authorization.

## 6. Main API areas

All routes are mounted below `/api/v1`.

| Capability | Route / method |
|---|---|
| Health | `GET /health` |
| Authentication | `/auth/*` |
| Dashboard summary | `GET /dashboard/summary` |
| Tickets list/create | `GET/POST /tickets` |
| Ticket detail | `GET /tickets/{ticket_id}` |
| Generate resolution draft | `POST /tickets/{ticket_id}/resolve` |
| Review resolution | `POST /tickets/{ticket_id}/review?decision=...` |
| Webhook credentials | `/integrations/credentials` |
| External ticket webhook | `POST /integrations/webhooks/tickets` |
| Support mailbox create/list | `POST/GET /connectors/support-mailboxes` |
| Support mailbox update/delete | `PATCH/DELETE /connectors/support-mailboxes/{mailbox_id}` |
| Connect provider | `POST /connectors/{provider}/connect` |
| List connections | `GET /connectors/connections` |
| Connection status | `GET /connectors/connections/{connection_id}/status` |
| Disconnect connection | `DELETE /connectors/connections/{connection_id}` |
| Files and ingestion | `/files/*` |
| Conversations and messages | `/conversations/*` |
| Chat executions | `/conversations/{conversation_id}/executions*` |
| Pending actions | `/pending-actions/*` |

Consult the generated OpenAPI document at `/docs` for exact request/response schemas and query parameters.

### Ticket review decisions

The review endpoint currently accepts:

- `approve`
- `edit`
- `reject`
- `escalate`
- `resolve`

`approve` records `approved_for_manual_send`; it does not send a customer email. `edit` requires `draft_response`. `resolve` marks the ticket resolved. The API is protected by the existing authentication and CSRF dependencies.

## 7. Support inbox and email ingestion

### Configuration and connection

Support inbox setup is separate from ordinary AI-tool OAuth:

1. Create a support mailbox with `support_email`, optional `subject_keywords` and `batch_size`.
2. Connect Gmail using `purpose: "support_inbound"` and `support_mailbox_id`.
3. The Composio connection is associated with that mailbox.
4. Only connected Gmail connections with purpose `support_inbound` and enabled mailbox configuration are polled.

A general Gmail connection uses `purpose: "general"` and is not used by the support-email polling worker.

### Polling behavior

The worker:

- Discovers the `GMAIL_FETCH_EMAILS` action from the connected Gmail toolkit.
- Executes it against the specific connected account.
- Searches unread inbox messages from the last 30 days.
- Applies configured subject keywords to the Gmail search query when configured.
- Fetches bounded batches (default 15, capped at 20 by mailbox configuration and worker limits).
- Classifies messages through `email_classification_service`.
- Passes eligible emails through `persist_external_ticket`.
- Uses an account/message-based external ID and `IntegrationEvent` for idempotency.
- Persists skipped classification outcomes so they can be reclassified when policy/model behavior changes.
- Maintains a page-token checkpoint and avoids advancing it when a message-processing error occurs.

The current code does not call a Gmail message-modification action. Therefore it does not remove the `UNREAD` label after ticket creation. Implement that separately with failure-safe semantics before relying on unread state as the sole retry mechanism.

### Current email outcomes

- `created`: ticket and integration event persisted.
- `duplicate`: an existing event was found; no second ticket is created.
- `skipped`: classification rejected the message; a skipped integration event is persisted.
- `errors`: processing failed and the page checkpoint is not advanced.

Do not delete integration events as a routine way to reprocess messages. Reclassification of previously skipped events is already supported by the current ingestion service.

## 8. Ticket ingestion and resolution

### Ingestion

Both webhook and email ingestion use `persist_external_ticket` for shared persistence behavior. Email-only classification options are passed by the email worker; webhook ingestion does not use mailbox keywords or Gmail labels.

The service checks for an existing event, classifies email where applicable, detects likely duplicates, runs ticket triage, loads customer history, creates the ticket and persists the integration event in a transaction.

Ticket content is operational data. It is not automatically inserted into the company knowledge index.

### Resolution

`POST /api/v1/tickets/{ticket_id}/resolve` enqueues `awc.resolve_support_ticket`. The Celery task invokes the Supervisor's support-ticket workflow, which runs the Support Resolution graph.

The graph currently includes:

1. Triage
2. Customer context and duplicate check
3. Knowledge retrieval
4. Context preparation
5. Optional tools step
6. Draft generation
7. Human-review gate

The generated draft and execution trace are stored in `SupportTicket.resolution`. The worker updates the ticket to `awaiting_review` after successful draft generation unless it is already a duplicate, escalated or resolved.

The email polling worker does not currently dispatch this resolution task automatically after ticket creation. That is planned work.

## 9. Knowledge ingestion and retrieval

1. Upload a supported file through `/files`.
2. Start ingestion through the relevant ingestion endpoint/task.
3. Extract text and metadata.
4. Chunk eligible text and generate embeddings.
5. Store vectors in Chroma and lexical index data in SQLite FTS5/BM25.
6. Retrieve only eligible, active, completed, owner-scoped sources.
7. Combine dense and lexical candidates, fuse/rerank and assemble bounded context.

Company-wide workspace knowledge and conversation-specific files must remain distinct. Ticket content is not automatically indexed as company knowledge.

## 10. Database schema workflows

The project retains two schema workflows:

- **Alembic:** versioned migration history.
- **Development schema synchronizer:** compares registered SQLAlchemy models with PostgreSQL. Preview before applying:

```bash
python -m scripts.sync_dev_schema
python -m scripts.sync_dev_schema --apply
```

Destructive changes require explicit review and approval:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

The development-only reset drops and recreates registered model tables and does not modify Alembic history:

```bash
python -m scripts.reset_dev_schema --confirm
```

Use reset only against a disposable development database. See `docs/DB_SCHEMA_MIGRATION.md`.

## 11. Tests and verification

```bash
pytest -q
python -m compileall -q app tools scripts
```

Run in the project's Python 3.11 virtual environment. Provider-backed smoke tests require configured services and valid credentials. A passing unit test or compile check does not prove that external OAuth, Composio actions, Gmail polling, storage or model calls work end to end.

Relevant test areas include email classification/worker action discovery, external ticket ingestion, triage, duplicate detection, support resolution, retrieval security, document ingestion, chat citations and background execution.

## 12. Next backend milestones

1. Implement Gmail mark-as-read only after successful durable processing (including confirmed duplicates); leave messages unread on transient failures or rejected/non-support messages under the agreed policy.
2. Verify polling across multiple Beat intervals, retries, page tokens and idempotency.
3. Automatically enqueue resolution after a newly created eligible ticket commits, with idempotent dispatch.
4. Add persistent ticket workflow-run and stage records/API for the Automations UI.
5. Add stage updates and final outcome transitions for review decisions and failures.
6. Keep automatic review bypass disabled until a documented low-risk policy is designed and tested.

Do not document any of these planned items as implemented until code and tests confirm them.
