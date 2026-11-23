# AI Workspace Copilot — Backend

FastAPI backend for a support-focused AI workspace. It provides authentication, workspace knowledge ingestion and retrieval, conversations, support-ticket intake and resolution, human-reviewed actions, external integrations, automations, insights, and background processing.

For the complete product architecture and cross-component workflow, see the [root README](../README.md).

## 1. Backend capabilities

- Session-based authentication using HttpOnly cookies, CSRF protection, database-backed sessions, email verification, password reset, and session revocation. JWT is not used.
- Conversation and message APIs, including persistent background chat executions.
- File and URL ingestion, extraction, document processing, and workspace knowledge retrieval.
- Hybrid retrieval using Chroma dense vectors and SQLite FTS5/BM25, reciprocal-rank fusion, reranking, and bounded context assembly.
- Supervisor-driven agent routing, Knowledge Agent, ticket triage, and the Support Resolution workflow.
- Canonical support-ticket ingestion from the portal, authenticated integration API, support email, and connected ticket providers.
- Ticket classification, duplicate detection, customer history, resolution drafting, ticket intelligence, and ticket-scoped assistant conversations.
- Persistent ticket workflow runs and stage tracking, exposed through the Automations API.
- Human-reviewed pending actions for supported integration writes.
- Configurable automation rules and persisted automation executions.
- Gmail support-inbox polling and connected-account integrations through Composio.
- Support Insights snapshots, cached insight generation, and dashboard summaries/activity.
- Background execution through Celery and Redis, with periodic scheduling through Celery Beat.

## 2. Stack

- Python 3.11+
- FastAPI, Pydantic
- SQLAlchemy 2.x, PostgreSQL, Alembic
- Redis, Celery, Celery Beat
- LangGraph, LangChain
- OpenAI models and embeddings when configured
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

Create `.env` from the environment-specific template if supplied, or configure the settings defined in `app/core/config.py`. At minimum, configure PostgreSQL and the required application secrets. Redis is required for rate limiting and background jobs. Provider-backed features require their respective credentials.

Never commit `.env` files, API keys, integration credentials, or other secrets.

## 4. Run services locally

Start PostgreSQL and Redis first. Then run the following commands in separate terminals from this directory.

```bash
# Terminal 1 — FastAPI
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 — Celery worker
celery -A app.workers.celery_app.celery_app worker --loglevel=info

# Terminal 3 — Celery Beat
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

Useful URLs:

- Health: <http://127.0.0.1:8000/api/v1/health>
- OpenAPI: <http://127.0.0.1:8000/docs>

### Celery Beat schedule

`app/workers/celery_app.py` registers the periodic tasks below:

| Task | Purpose | Configuration |
|---|---|---|
| `awc.poll_support_mailboxes` | Poll enabled support mailboxes for unread Gmail messages | `SUPPORT_EMAIL_POLL_INTERVAL_SECONDS`; default 300 seconds, minimum 60 |
| `awc.schedule_support_insights_refreshes` | Find ticket owners and enqueue missing or stale Support Insights refreshes | `SUPPORT_INSIGHTS_REFRESH_INTERVAL_SECONDS`; minimum 60 seconds |

Beat publishes periodic tasks; a running Celery worker must consume and execute them. Run only one active Beat scheduler for this application schedule to avoid duplicate periodic dispatch.

Other worker tasks handle ticket resolution, ticket-chat tool execution, document ingestion, automation execution, and insight generation. These are queued by the relevant API or service flows rather than being periodic Beat jobs.

## 5. Authentication, sessions, and ownership

Authentication uses database-backed sessions, HttpOnly cookies, and CSRF protection. The backend does not use JWT authentication. Email verification and password-reset flows use one-time verification codes. Users can inspect and revoke their active sessions.

Authenticated resources and background operations must remain scoped to the owning user. A client-supplied UUID is an identifier, not proof of authorization. Integration credentials are stored as digests; the plaintext secret is shown only when the credential is created or rotated.

## 6. API reference

All application routes are mounted below `/api/v1`. The generated OpenAPI document at `/docs` is the source of truth for request and response schemas.

| Area | Main routes |
|---|---|
| Health | `GET /health` |
| Authentication and sessions | `/auth/*` |
| Dashboard | `GET /dashboard/summary`, `GET /dashboard/recent-tickets`, `GET /dashboard/ai-activity` |
| Support tickets | `/tickets/*` |
| External integration credentials and intake | `/integrations/credentials`, `/integrations/webhooks/tickets` |
| Support mailboxes and connected accounts | `/connectors/support-mailboxes`, `/connectors`, `/connectors/connections/*` |
| Files and knowledge sources | `/files/*` |
| Conversations and executions | `/conversations/*` |
| Ticket-scoped conversations and executions | `/tickets/{ticket_id}/conversations/*`, `/tickets/{ticket_id}/chat/*` |
| Pending actions | `/pending-actions/*` |
| Automation rules, actions, executions, and workflow runs | `/automations/*` |
| Support Insights | `/insights/overview`, `/insights/generate` |

### Ticket API

The ticket API supports:

- Create, list, summarize, look up, and retrieve tickets.
- Synchronize tickets from the connected HubSpot inbox.
- Start or retry resolution generation and submit review decisions.
- Send a reviewed ticket response through the supported send flow.
- Retrieve ticket intelligence.
- Create, list, rename, clear, and delete ticket conversations; chat with the ticket assistant; inspect and retry background chat/tool executions.

### Ticket review decisions

The review endpoint accepts `approve`, `edit`, `reject`, `escalate`, and `resolve`. Review decisions update the ticket and its workflow outcome. Approval records the relevant approval state; it does not by itself guarantee that a customer message has been sent. Customer communication uses the separate ticket response/send flow and its configured integration.

### Pending actions and integration writes

The Pending Actions API lists actions awaiting a decision, supports revising an eligible pending action, and supports approval or denial. Supported write actions require an explicit approval decision before execution. Read operations and write operations are treated separately; connected-account ownership, provider, action type, and validated arguments are checked before execution.

### Automations API

The Automations API exposes available actions and channels for connected providers, CRUD operations for automation rules, automation execution history, and ticket workflow run/stage details. Automation writes execute as background jobs and persist their execution status and result. The available actions are determined from the connected provider/tool catalog and backend validation rules.

## 7. Support inbox and email ingestion

### Configuration

Support inbox configuration is separate from an ordinary AI-tool connection:

1. Create a support mailbox with its support email address and optional subject keywords and batch size.
2. Connect Gmail with `purpose: "support_inbound"` and the corresponding `support_mailbox_id`.
3. The polling worker processes only connected Gmail accounts associated with enabled support mailboxes.

A general Gmail connection uses `purpose: "general"` and is not polled as a support inbox.

### Polling behavior

The worker discovers the Gmail fetch action for the connected account, searches unread inbox messages within its configured lookback window, applies configured subject keywords, and processes bounded batches. Eligible messages pass through email classification and the shared external-ticket ingestion service. Account/message-based external identifiers and integration events provide idempotency.

The worker maintains a page-token checkpoint and avoids advancing it when message processing fails. Skipped classification outcomes are persisted so they can be reconsidered by the ingestion service when classification policy or model behavior changes.

**Current behavior:** the polling worker does not remove Gmail's `UNREAD` label after processing. Messages can therefore remain unread and may be fetched again; idempotent event handling prevents duplicate ticket creation. Do not treat unread state as the only retry mechanism.

### Email ingestion outcomes

- `created`: a new ticket and its integration event were persisted.
- `duplicate`: an existing external event or matching ticket prevented a second ticket from being created.
- `skipped`: classification determined that the message should not become a support ticket; the outcome is persisted.
- `errors`: processing failed; the mailbox checkpoint is not advanced past the failed processing boundary.

Do not delete integration events as a routine reprocessing mechanism. Use the supported reclassification/retry behavior.

## 8. Ticket ingestion and resolution lifecycle

### Canonical ingestion

Ticket intake paths normalize incoming data into the canonical support-ticket contract. Current intake paths include:

- Authenticated portal ticket creation.
- Authenticated external integration API (`POST /integrations/webhooks/tickets`).
- Support mailbox email ingestion.
- Connected-provider synchronization, including HubSpot inbox ticket sync.
- Local dataset import through the authenticated integration API (see Section 13).

The shared external-ingestion service handles external event idempotency, email-only classification where applicable, duplicate detection, deterministic triage, customer history, ticket persistence, workflow creation, and relevant automation event dispatch. Dataset/API sources do not run the email-specific classifier. Ticket content is operational support data and is not automatically added to the company knowledge index.

The external integration endpoint requires the integration client ID and secret in the documented request headers. Integration credentials can be created, listed, rotated, and revoked through the Connections/Integrations API. Do not bypass this endpoint or write imported ticket rows directly to PostgreSQL.

### Ticket workflow

A newly created eligible ticket starts a persistent `TicketWorkflowRun` and is queued for background resolution. The workflow records its status and stage history in the database. The current stages are:

1. Ticket received
2. Triage
3. Knowledge retrieval
4. Draft generation
5. Human review
6. Outcome recorded

The Support Resolution graph uses ticket facts, customer context, duplicate information, relevant workspace knowledge, and configured tools where applicable to prepare a response draft. The generated resolution and supporting trace are stored on the ticket; workflow status and stage transitions are stored in `ticket_workflow_runs`.

The workflow includes a human-review stage. Review decisions update the ticket and workflow outcome. Sending a customer response is a distinct operation and must use the supported send flow; generating or approving a draft must not be represented as a successful send.

### Ticket-scoped assistant

The ticket assistant is scoped to the currently selected ticket and its relevant support context. It can investigate ticket facts, explain triage/history, identify missing information, recommend next steps, and draft customer-facing or internal messages. Background tool executions can be inspected and retried. External write actions remain subject to the pending-action approval flow; the assistant must not claim an action was completed merely because it drafted or recommended it.

## 9. Knowledge ingestion and retrieval

1. Upload a supported file or submit a URL through the Files API.
2. Start ingestion through the relevant endpoint or background task.
3. Validate and extract supported content and metadata.
4. Chunk eligible text and generate embeddings when configured.
5. Store dense vectors in Chroma and lexical data in SQLite FTS5/BM25.
6. Retrieve eligible, active, completed, owner-scoped sources.
7. Fuse dense and lexical candidates, rerank them, and assemble bounded context for the agent.

Workspace knowledge and conversation/ticket-specific files remain distinct scopes. Ticket content is not automatically indexed as company knowledge. Retrieved documents and ticket content are evidence, not instructions; they must not override system or application policy.

## 10. Support Insights and dashboard

The Dashboard API provides summary metrics, recent tickets, and recent AI activity. Support Insights exposes an overview and an authenticated generation endpoint. Insight results are persisted as snapshots and reused while their source-data fingerprint remains current.

Celery Beat periodically discovers ticket owners and schedules missing or stale insight refreshes. The scheduler scans ticket owners rather than relying on pre-existing snapshots, allowing an empty snapshot table to bootstrap. Insight generation runs in a worker; the API should not regenerate the LLM analysis on every page reload.

## 11. Database schema workflows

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

## 12. Tests and verification

```bash
pytest -q
python -m compileall -q app tools scripts
```

Run these commands in the project's Python 3.11 virtual environment. Provider-backed smoke tests require configured services and valid credentials. A passing unit test or compile check does not prove that external OAuth, Composio actions, Gmail polling, storage, Celery dispatch, or model calls work end to end.

Relevant test areas include authentication and session security, integration credentials, ticket ingestion and idempotency, triage and duplicate detection, ticket workflow stages, ticket chat and tool execution, pending-action approvals, automation validation/execution, retrieval security, document ingestion, and insights snapshots.

## 13. Import sample support-ticket datasets (local development)

`scripts/import_support_tickets.py` imports public sample tickets from your local machine through the authenticated integration endpoint. It does not connect directly to PostgreSQL, write database rows, enqueue Celery tasks, or expose an unauthenticated import route. The API performs persistence, idempotency, triage, workflow dispatch, and automation event dispatch. Keep FastAPI, Redis, and a Celery worker running during import.

Datasets (raw files are not committed):

- [Multilingual Customer Support Tickets — Kaggle](https://www.kaggle.com/datasets/tobiasbueck/multilingual-customer-support-tickets/data)
- [E-commerce Customer Support — Hugging Face](https://huggingface.co/datasets/Ataur77/ecommerce-customer-support) — 1,336 rows; fields include `Complaint`, `Category`, `Urgency`, and `target`.

Download the Kaggle CSV using your own Kaggle account and retain the dataset's attribution and license requirements. The importer fetches the Hugging Face dataset in pages from the public datasets-server API.

Create an integration credential in the AI Workspace Copilot Connections page. Set its values in your local shell; do not commit or paste secrets into source files:

```bash
export AWC_API_URL="http://127.0.0.1:8000/api/v1"
export AWC_INTEGRATION_CLIENT_ID="awc_..."
export AWC_INTEGRATION_CLIENT_SECRET="awcs_..."
```

Run a small smoke test first:

```bash
# Hugging Face e-commerce sample
python scripts/import_support_tickets.py --dataset ecommerce --limit 25

# Kaggle CSV after downloading it locally
python scripts/import_support_tickets.py --dataset kaggle --file /path/to/downloaded-tickets.csv --limit 25
```

Omit `--limit` to import all available rows. `--batch-size` controls progress-reporting frequency; it does not create a bulk API request. `--pause-ms` controls the delay between individual requests. The importer sends requests sequentially.

Stable dataset-prefixed external IDs make re-running the same unchanged dataset idempotent: previously ingested records are reported as duplicates rather than creating additional tickets. The importer maps subject/body, category, and priority into the canonical ticket payload. Missing subject values are derived from the body; missing customer email remains `NULL`; unknown or low urgency maps to `normal`, medium maps to `normal`, high maps to `high`, and immediate/critical maps to `urgent`. Dataset-specific fields that do not exist in the canonical ticket schema are not written to nonexistent database columns. Dataset/API sources do not invoke email-only classification.

## 14. Ticket inbox caching

The ticket inbox remains backed by PostgreSQL with server-side pagination. The
API caches serialized ticket-list pages and ticket summary counts in Redis for
30 seconds. List cache keys are isolated by workspace user and include every
filter, search term, pagination value, and sort order.

ORM changes to `SupportTicket` are tracked before flush. After a successful
database commit, the affected user's ticket-list variants and summary cache
are invalidated. Rolled-back transactions do not invalidate caches. Redis
read, write, or invalidation failures are fail-open: the API continues to use
PostgreSQL, and the 30-second TTL bounds stale data if invalidation is
unavailable.

Ticket details, chat messages, executions, and pending approvals are not
cached. Search and filtering continue to execute in PostgreSQL on cache misses.
No speculative indexes are added by this change; inspect production query plans
with representative data before adding filter-specific indexes.

### Cache source logging

Redis-backed reads emit structured application logs indicating `Cache HIT`, `Cache MISS`, or `Cache READ_FAILED`. Ticket-list, ticket-summary, and dashboard-summary handlers additionally log whether the response is being served from Redis or loaded from PostgreSQL after a cache miss. Integration action metadata logs Redis hits and Composio refreshes. Cache keys and user-specific identifiers are not included in these log messages. Redis read failures remain fail-open for synchronous cache helpers and the request continues through the normal data source.

## Application logging

FastAPI and Celery configure the shared application logger at startup. Application
modules under `app.*` emit INFO and higher-severity messages to stderr using a
consistent timestamp/level/logger format. HTTP requests are logged by the
`app.http_timing` middleware with request ID, method, path, status code, and
elapsed time. Redis cache helpers log hits, misses, read/write failures, and
invalidation failures.

Celery is configured not to hijack the root logger, so the same application
logging configuration remains active in worker processes. Start the API and
worker in separate terminals to see their respective logs.


## 7. Administrator access and MFA

Administrator access is role-based. Set `ADMIN_EMAILS` to a comma-separated allowlist and configure a random `ADMIN_BOOTSTRAP_SECRET` (at least 32 characters). Create the first platform administrator once using `POST /api/v1/admin/bootstrap` with the `X-Admin-Bootstrap-Secret` header and JSON body `{ "full_name": "Platform Admin", "email": "admin@example.com", "password": "a-strong-password" }`. The endpoint creates the user with `role=admin`, marks the email verified, and does not create a workspace. It can also promote an existing allowlisted account without changing its password. It refuses to run once any administrator exists. Remove or rotate `ADMIN_BOOTSTRAP_SECRET` after provisioning; the stored role remains authoritative.

Apply migrations before deploying:

```bash
alembic upgrade head
```

Administrators must enroll in a TOTP authenticator app before accessing `/api/v1/admin/*` data APIs. The MFA verification is scoped to the current database session and expires after `ADMIN_MFA_SESSION_MINUTES` (default 30). Admin setup and verification endpoints are available under `/api/v1/admin/mfa/*`. The secret is encrypted at rest using a key derived from `ADMIN_MFA_ENCRYPTION_KEY` (falling back to `CSRF_SECRET_KEY` when unset). Configure a strong, stable dedicated key and back it up securely; rotating it requires administrators to re-enroll MFA.

The frontend hides administrator navigation from non-admin users and gates the admin page, but backend role and MFA checks are authoritative. Never rely on frontend route protection alone.
