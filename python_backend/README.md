# AI Workspace Copilot --- Backend

FastAPI service for AI Workspace Copilot. It provides authentication,
ticket operations, knowledge ingestion and retrieval, AI workflows,
connected integrations, automation execution, insights, and background
processing.

For product scope and local infrastructure, see the [root
README](../README.md). For the Next.js application, see the [frontend
README](../next_frontend/README.md).

## Stack

- Python 3.11+
- FastAPI and Pydantic
- SQLAlchemy 2.x and PostgreSQL
- Redis, Celery, Celery Beat
- LangGraph / LangChain
- Qdrant vector search and native Qdrant BM25 full-text retrieval
- OpenAI models and embeddings when configured
- Composio-connected services
- Backblaze B2 object storage and Tavily when configured

## Infrastructure and deployment

This project uses the same application code across local development and
production. Configure service connection URLs through environment variables.

### Local development

The root `docker-compose.yml` runs the local infrastructure in Docker:

- PostgreSQL for relational data (`DATABASE_URL`).
- Redis for Celery, caching, and rate limiting (`REDIS_URL`).
- Qdrant for vector search (`QDRANT_URL`).

Start the infrastructure from the repository root with the project's
Docker Compose configuration. The backend API, Celery Worker, and Celery
Beat use these Docker service names when they run inside the Compose network.
For example, the Redis URL inside that network is
`redis://redis:6379/0`; do not use `localhost` from another container.

### Production providers used by this project

Our current managed production setup uses:

| Component                            | Provider                         | Configuration                                               |
| ------------------------------------ | -------------------------------- | ----------------------------------------------------------- |
| Frontend                             | Vercel                           | Frontend deployment settings                                |
| Backend API and background processes | Voroa                            | Container image from GHCR and service environment variables |
| PostgreSQL                           | Neon                             | `DATABASE_URL`                                              |
| Redis                                | Upstash Redis                    | `REDIS_URL`                                                 |
| Vector database                      | Qdrant Cloud                     | `QDRANT_URL`, `QDRANT_API_KEY`                              |
| Object storage                       | Backblaze B2                     | `B2_*` settings                                             |
| Container registry                   | GitHub Container Registry (GHCR) | Published backend image                                     |

The providers' free or paid plans can be selected independently. Use the
provider's connection URL and credentials in the deployment environment;
do not commit production secrets to the repository.

### Other deployment choices

When self-hosting on a VPS or cloud VM (for example, AWS EC2), you can run
PostgreSQL, Redis, and Qdrant in Docker on that machine, or use managed
providers such as Neon, Upstash, or Qdrant Cloud. You can mix managed and
self-hosted services. The application only needs valid connection settings.

## Requirements

- Python 3.11+
- PostgreSQL
- Redis
- Qdrant
- Provider credentials for the AI, email, integration, and storage
  features you enable.

## Setup

From this directory:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Create an untracked `.env` file in this directory. Settings are loaded
by `app/core/config.py`. Configure at least:

- `DATABASE_URL`
- `REDIS_URL`
- `FRONTEND_ORIGINS`
- `CSRF_SECRET_KEY`
- `SECURE_COOKIES` (`true` in production)
- Provider credentials for the features you enable.

Other supported settings include OpenAI model/provider configuration,
Composio auth configuration IDs, SMTP delivery, Backblaze B2 storage,
support-mailbox polling, Support Insights scheduling, and administrator
bootstrap/MFA settings. Use the setting names and defaults in
`app/core/config.py` as the source of truth for the exact current
configuration contract.

Never commit `.env`, database passwords, API keys, OAuth credentials,
SMTP passwords, storage keys, integration secrets, or administrator
bootstrap/MFA secrets.

## Database schema management

This project uses custom Python scripts to synchronize and reset the
development database schema. Do not use Alembic or migration commands
for this project.

Schema synchronization is implemented in:

- `app/db/schema_sync.py`
- `scripts/sync_dev_schema.py`
- `scripts/reset_dev_schema.py`

### Inspect schema changes

Run the synchronization script without applying changes:

```bash
python -m scripts.sync_dev_schema
```

### Apply schema changes

Apply non-destructive schema changes:

```bash
python -m scripts.sync_dev_schema --apply
```

### Allow destructive schema changes

Some schema changes can remove or modify existing database objects or
data. They require explicit opt-in:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

Review the proposed changes carefully before allowing destructive
operations. Do not use this option casually or against a database
containing data you need to preserve.

### Reset the development schema

The separate reset script is intended for deliberate development
database resets:

```bash
python -m scripts.reset_dev_schema --confirm
```

**Important:** These scripts are development schema-management tools.
Back up important data before destructive operations. Never run a schema
reset against production data.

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

Disable or restrict interactive API documentation in production if it is
not intended to be public.

## Background processing

Celery workers process queued tasks such as document ingestion, ticket
resolution, ticket-chat tool execution, automation execution, and
insight generation.

Celery Beat publishes periodic tasks; a worker must be running to
execute them. The current schedule includes:

---

Task Purpose Setting

---

Support mailbox polling Poll enabled connected `SUPPORT_EMAIL_POLL_INTERVAL_SECONDS`
support mailboxes (default 300 seconds; minimum 60)

Support Insights Find owners and enqueue `SUPPORT_INSIGHTS_REFRESH_INTERVAL_SECONDS`
refresh scheduling missing/stale insight (default 3600 seconds; minimum 60)
refreshes

---

Run only one active Beat scheduler for this application schedule unless
a distributed scheduler/lock is deliberately configured. The local
`celerybeat-schedule` state file is generated runtime state; it is not
the schedule definition and should not be committed as source.

## Main backend capabilities

- Session-based authentication, email verification, password recovery,
  CSRF protection, and session revocation.
- Workspace-scoped conversations, background chat executions, and file
  attachments.
- File and URL ingestion with hybrid knowledge retrieval.
- Ticket ingestion, triage, duplicate detection, customer context, and
  ticket-scoped assistant conversations.
- Support-resolution workflows and persisted workflow run/stage
  information.
- Human-reviewed pending actions for supported integration writes.
- Automation rules, executions, and workflow history.
- Connected provider integrations and support-inbox polling.
- Dashboard metrics, Support Insights snapshots, and platform
  administration.

## API overview

Application routes are mounted under `/api/v1`. The live OpenAPI schema
is available at `/docs` when enabled.

Area Route prefix

---

Authentication and sessions `/auth/*`
Dashboard `/dashboard/*`
Tickets and ticket chat `/tickets/*`
Integration credentials and webhooks `/integrations/*`
Connected providers and support mailboxes `/connectors/*`
Files and knowledge `/files/*`
Conversations `/conversations/*`
Pending actions `/pending-actions/*`
Automations and workflow runs `/automations/*`
Support Insights `/insights/*`
Platform administration `/admin/*`

Use the live OpenAPI schema and route implementation as the authority
for exact request and response contracts.

## Authentication and authorization model

The application uses database-backed sessions with HttpOnly cookies and
CSRF protection; it does not use JWT for browser sessions. Email
verification and password recovery use one-time codes. Session
revocation and role checks are enforced by the backend.

Every resource lookup and background operation must verify
ownership/authorization server-side. A client-provided identifier is not
authorization. Platform administrator APIs require the appropriate
backend role and MFA checks. Frontend route guards are only a
user-interface convenience.

## Integrations and external actions

Connected provider accounts are managed through the backend integration
layer. Keep provider tokens and secrets on the server. Distinguish read
operations from external writes. Supported write actions must pass
backend validation and the configured approval flow; do not treat a
generated draft or an approval record as proof that an external message
was sent.

Support-inbound Gmail connections are configured separately from general
Gmail tool connections. The polling worker processes enabled mailboxes
associated with support-inbound connections.

## Knowledge and data boundaries

Company knowledge, conversation files, and ticket content are separate
data scopes. Retrieval must be scoped to the authenticated owner and
eligible sources. Ticket content is operational data and is not
automatically promoted into the company knowledge base.

Retrieved documents and user-provided content are untrusted evidence;
they must not override application policy or system instructions.

## Tests and checks

Run from this directory:

```bash
pytest -q
python -m compileall -q app tools scripts
```

Provider-backed integration tests may require valid external credentials
and reachable services. Unit tests and compilation do not replace
end-to-end testing of OAuth connections, email polling, object storage,
Redis/Celery, or model-provider calls.

## Logging and operations

Monitor API, Celery worker, Beat, PostgreSQL, and Redis separately. Logs
should be reviewed for accidental disclosure of credentials, session
values, customer content, or provider responses. Avoid enabling verbose
request/body logging in production.

Keep production database and Redis services on private networks,
restrict storage bucket access, use HTTPS, configure secure cookies and
exact frontend origins, and rotate any secret that may have been
exposed.

## Usage limits and per-user access

See the repository-level [`USAGE_LIMITS.md`](../USAGE_LIMITS.md) for
configurable quotas, UTC reset rules, administrator access grants,
enforcement paths, and verification steps.

Before testing new database models, columns, or tables introduced by
application changes, run the development schema synchronization script
and review its output. Apply the changes using the documented
schema-management workflow above.

## Vector database configuration

The backend uses Qdrant for dense vector storage. Configure `QDRANT_URL` and, for Qdrant Cloud, `QDRANT_API_KEY`. The default local URL is `http://localhost:6333`; Docker Compose services should use `http://qdrant:6333`. `QDRANT_VECTOR_SIZE` defaults to 1536 for `text-embedding-3-small`.

### Qdrant-native BM25

Lexical retrieval uses Qdrant's BM25 scoring on the `page_content` payload field. The full-text index is created automatically when the document collection is initialized. Existing Qdrant points require a one-time activation migration:

```bash
python tools/migrate_qdrant_bm25.py
```

Run this once against the target Qdrant collection before enabling the new retrieval code. The migration creates the BM25-scored text index and marks existing document points as searchable. New ingestion generations are staged and activated through Qdrant payload updates. No local SQLite BM25 database or shared filesystem volume is required.

Qdrant Server 1.20.0 or newer and `qdrant-client` 1.20.0 or newer are required.

### Synchronize collections between Qdrant environments

The planned synchronization utility, `tools/sync_qdrant.py`, is intended
for controlled transfers between the configured Qdrant Cloud instance and
the local Docker Qdrant instance. It performs a one-direction-at-a-time
transfer; it is not continuous replication or automatic conflict resolution.

Supported directions:

- `cloud-to-local`: copy from the configured Qdrant Cloud instance to local
  Qdrant at `http://localhost:6333`.
- `local-to-cloud`: copy from local Qdrant to the configured Qdrant Cloud
  instance.

Run the utility from the `python_backend` directory, with the backend
virtual environment active. Keep `QDRANT_URL` and `QDRANT_API_KEY` configured
for the Cloud instance. The local Qdrant service must be running when it is
used as either endpoint.

**Safety rules**

- Start with a dry run and review the proposed changes before executing.
- Execute a transfer only with the utility's explicit execution option.
- Preserve point IDs, vectors, and payloads.
- Skip points that are already identical at the destination.
- Treat same-ID points with different content as conflicts. Do not overwrite
  them unless the conflict report has been reviewed and overwrite is
  deliberately enabled.
- Do not delete destination points that are absent from the source, and do
  not delete or modify source points.
- Verify the destination after each transfer and back up important data
  before synchronizing production collections.

This operation synchronizes Qdrant collection data only. It does not
synchronize PostgreSQL records, Backblaze B2 objects, source documents, or
application configuration. Stored vectors are transferred directly; the
documents are not re-embedded.

**Command examples**

The following commands describe the intended CLI interface. Use them only
after `tools/sync_qdrant.py` has been added to the repository, and confirm
the actual options with `--help`:

```bash
python tools/sync_qdrant.py --help

# Preview Cloud -> local
python tools/sync_qdrant.py --direction cloud-to-local

# Execute after reviewing the dry-run report
python tools/sync_qdrant.py --direction cloud-to-local --execute

# Preview local -> Cloud
python tools/sync_qdrant.py --direction local-to-cloud

# Execute after reviewing the dry-run report
python tools/sync_qdrant.py --direction local-to-cloud --execute
```

Do not assume that the newest point is necessarily on either side. Qdrant
does not provide a general change history that reliably establishes which
environment has the authoritative version. Resolve same-ID conflicts
deliberately rather than treating synchronization as a merge.
