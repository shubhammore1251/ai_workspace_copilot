# AI Workspace Copilot — Backend

FastAPI service for AI Workspace Copilot. It provides authentication, ticket operations, knowledge ingestion and retrieval, AI workflows, connected integrations, automation execution, insights, and background processing.

For product scope and local infrastructure, see the [root README](../README.md). For the Next.js application, see the [frontend README](../next_frontend/README.md).

## Stack

- Python 3.11+
- FastAPI and Pydantic
- SQLAlchemy 2.x, PostgreSQL, Alembic
- Redis, Celery, Celery Beat
- LangGraph / LangChain
- Chroma and SQLite FTS5/BM25 retrieval
- OpenAI models and embeddings when configured
- Composio-connected services
- Backblaze B2 object storage and Tavily when configured

## Requirements

- Python 3.11+
- PostgreSQL
- Redis
- Provider credentials for the AI, email, integration, and storage features you enable.

The root `docker-compose.yml` starts PostgreSQL and Redis for local development.

## Setup

From this directory:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Create an untracked `.env` file in this directory. Settings are loaded by `app/core/config.py`. Configure at least:

- `DATABASE_URL`
- `REDIS_URL`
- `FRONTEND_ORIGINS`
- `CSRF_SECRET_KEY`
- `SECURE_COOKIES` (`true` in production)
- Provider credentials for the features you enable.

Other supported settings include OpenAI model/provider configuration, Composio auth configuration IDs, SMTP delivery, Backblaze B2 storage, support-mailbox polling, Support Insights scheduling, and administrator bootstrap/MFA settings. Use the setting names and defaults in `app/core/config.py` as the source of truth for the exact current configuration contract.

Never commit `.env`, database passwords, API keys, OAuth credentials, SMTP passwords, storage keys, integration secrets, or administrator bootstrap/MFA secrets.

## Database migrations

Start PostgreSQL, configure `DATABASE_URL`, then apply reviewed migrations:

```bash
alembic upgrade head
```

Do not use development schema reset/synchronization commands against production data. Back up the database before applying production migrations and review migration operations before deployment.

## Run the services

Run each process from this directory in a separate terminal.

```bash
# FastAPI API
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Celery worker
celery -A app.workers.celery_app.celery_app worker --loglevel=info

# Celery Beat scheduler (run one active instance for this schedule)
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

Useful local endpoints:

- Health: `http://127.0.0.1:8000/api/v1/health`
- OpenAPI: `http://127.0.0.1:8000/docs`

Disable or restrict interactive API documentation in production if it is not intended to be public.

## Background processing

Celery workers process queued tasks such as document ingestion, ticket resolution, ticket-chat tool execution, automation execution, and insight generation.

Celery Beat publishes periodic tasks; a worker must be running to execute them. The current schedule includes:

| Task | Purpose | Setting |
|---|---|---|
| Support mailbox polling | Poll enabled connected support mailboxes | `SUPPORT_EMAIL_POLL_INTERVAL_SECONDS` (default 300 seconds; minimum 60) |
| Support Insights refresh scheduling | Find owners and enqueue missing/stale insight refreshes | `SUPPORT_INSIGHTS_REFRESH_INTERVAL_SECONDS` (default 3600 seconds; minimum 60) |

Run only one active Beat scheduler for this application schedule unless a distributed scheduler/lock is deliberately configured. The local `celerybeat-schedule` state file is generated runtime state; it is not the schedule definition and should not be committed as source.

## Main backend capabilities

- Session-based authentication, email verification, password recovery, CSRF protection, and session revocation.
- Workspace-scoped conversations, background chat executions, and file attachments.
- File and URL ingestion with hybrid knowledge retrieval.
- Ticket ingestion, triage, duplicate detection, customer context, and ticket-scoped assistant conversations.
- Support-resolution workflows and persisted workflow run/stage information.
- Human-reviewed pending actions for supported integration writes.
- Automation rules, executions, and workflow history.
- Connected provider integrations and support-inbox polling.
- Dashboard metrics, Support Insights snapshots, and platform administration.

## API overview

Application routes are mounted under `/api/v1`. The live OpenAPI schema is available at `/docs` when enabled.

| Area | Route prefix |
|---|---|
| Authentication and sessions | `/auth/*` |
| Dashboard | `/dashboard/*` |
| Tickets and ticket chat | `/tickets/*` |
| Integration credentials and webhooks | `/integrations/*` |
| Connected providers and support mailboxes | `/connectors/*` |
| Files and knowledge | `/files/*` |
| Conversations | `/conversations/*` |
| Pending actions | `/pending-actions/*` |
| Automations and workflow runs | `/automations/*` |
| Support Insights | `/insights/*` |
| Platform administration | `/admin/*` |

Use the live OpenAPI schema and route implementation as the authority for exact request and response contracts.

## Authentication and authorization model

The application uses database-backed sessions with HttpOnly cookies and CSRF protection; it does not use JWT for browser sessions. Email verification and password recovery use one-time codes. Session revocation and role checks are enforced by the backend.

Every resource lookup and background operation must verify ownership/authorization server-side. A client-provided identifier is not authorization. Platform administrator APIs require the appropriate backend role and MFA checks. Frontend route guards are only a user-interface convenience.

## Integrations and external actions

Connected provider accounts are managed through the backend integration layer. Keep provider tokens and secrets on the server. Distinguish read operations from external writes. Supported write actions must pass backend validation and the configured approval flow; do not treat a generated draft or an approval record as proof that an external message was sent.

Support-inbound Gmail connections are configured separately from general Gmail tool connections. The polling worker processes enabled mailboxes associated with support-inbound connections.

## Knowledge and data boundaries

Company knowledge, conversation files, and ticket content are separate data scopes. Retrieval must be scoped to the authenticated owner and eligible sources. Ticket content is operational data and is not automatically promoted into the company knowledge base.

Retrieved documents and user-provided content are untrusted evidence; they must not override application policy or system instructions.

## Tests and checks

Run from this directory:

```bash
pytest -q
python -m compileall -q app tools scripts
```

Provider-backed integration tests may require valid external credentials and reachable services. Unit tests and compilation do not replace end-to-end testing of OAuth connections, email polling, object storage, Redis/Celery, or model-provider calls.

## Logging and operations

Monitor API, Celery worker, Beat, PostgreSQL, and Redis separately. Logs should be reviewed for accidental disclosure of credentials, session values, customer content, or provider responses. Avoid enabling verbose request/body logging in production.

Keep production database and Redis services on private networks, restrict storage bucket access, use HTTPS, configure secure cookies and exact frontend origins, and rotate any secret that may have been exposed.
