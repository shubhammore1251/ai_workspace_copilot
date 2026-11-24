# AI Workspace Copilot

AI Workspace Copilot is an AI-assisted support operations workspace. It brings support tickets, company knowledge, AI-assisted investigation, response drafting, integrations, workflow automation, and operational insights into one application.

The product is designed to help support teams work faster while retaining human control over customer-facing actions.

## Core capabilities

- **Ticket operations:** ingest, search, triage, classify, identify duplicates, and manage support tickets.
- **Knowledge assistance:** ingest company files and URLs, retrieve relevant evidence, and provide source-grounded answers.
- **AI support workflows:** investigate tickets, use customer and ticket context, and prepare suggested resolutions.
- **Human review:** review and manage proposed customer-facing actions before they are executed.
- **Connected tools:** connect supported services such as Gmail, Slack, and HubSpot.
- **Automations:** configure supported event-driven rules and inspect execution history.
- **Insights:** review ticket trends, operational metrics, and AI activity.
- **Platform administration:** manage platform-level security and monitor LLM usage.

## Technology

| Area | Technologies |
|---|---|
| Frontend | Next.js App Router, React, TypeScript |
| UI | Tailwind CSS, shadcn/ui |
| Backend API | Python, FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Background jobs | Celery, Redis, Celery Beat |
| AI orchestration | LangGraph / LangChain |
| Knowledge retrieval | Chroma, SQLite FTS5/BM25, reranking |
| Integrations | Composio and provider APIs |
| Object storage | Backblaze B2 when configured |

## Repository layout

```text
AI-Workspace-Copilot/
├── README.md
├── docker-compose.yml
├── next_frontend/
│   └── README.md
└── python_backend/
    └── README.md
```

The frontend and backend are separate applications. PostgreSQL and Redis are provided by the root Compose file for local development. The frontend, API, Celery worker, and Celery Beat are run separately unless your deployment environment defines additional services.

## Prerequisites

- Node.js version supported by the installed Next.js release and npm.
- Python 3.11 or later.
- Docker Engine and Docker Compose.
- PostgreSQL and Redis (the Compose file starts these locally).
- Provider credentials for the external services and AI features you enable.

## Quick start

### 1. Start local infrastructure

From the repository root:

```bash
docker compose up -d postgres redis
```

Optional local database UI:

```bash
docker compose --profile dev-tools up -d adminer
```

The database and Redis ports are bound to `127.0.0.1` in the supplied Compose configuration.

### 2. Configure and start the backend

Follow [`python_backend/README.md`](python_backend/README.md) for Python environment setup, required environment variables, migrations, API startup, and Celery processes.

### 3. Configure and start the frontend

Follow [`next_frontend/README.md`](next_frontend/README.md) for frontend installation, `NEXT_PUBLIC_API_BASE_URL`, and development commands.

### 4. Verify the services

The backend health endpoint is:

```text
http://127.0.0.1:8000/api/v1/health
```

The local API schema is available at `/docs` while the backend is running.

## Application workflow

At a high level:

1. A support ticket arrives through an enabled intake path.
2. The backend validates and persists the ticket, then performs triage and duplicate checks.
3. Relevant customer context and company knowledge are retrieved for the support workflow.
4. AI prepares a suggested response or recommended next action.
5. A human reviews the proposal and decides whether to approve, edit, reject, escalate, or resolve.
6. Supported external write actions are subject to the application's approval and authorization rules.
7. Workflow and usage information is available to authorized workspace and platform users.

The application distinguishes preparing or approving a draft from actually sending a customer-facing message. Consult the live application behavior and backend README for the exact flow supported by the current release.

## Configuration and secrets

Each application is configured through environment variables. Keep real values in local, untracked environment files or a deployment secret manager.

- Never commit `.env` files, API keys, OAuth credentials, database passwords, session/CSRF secrets, storage credentials, or webhook secrets.
- Do not expose backend-only secrets through `NEXT_PUBLIC_*` variables. Next.js public variables are bundled for browser access.
- Use HTTPS and secure cookie settings in production.
- Keep PostgreSQL and Redis on private networks in production; do not expose their ports publicly.
- Restrict object-storage buckets and use short-lived signed URLs where applicable.
- Rotate credentials if they are accidentally committed, logged, or shared.

## Local Docker services

The root `docker-compose.yml` starts PostgreSQL and Redis. Adminer is an optional development utility enabled with the `dev-tools` profile. It is not intended to be exposed in production.

The Compose file does not start the frontend, FastAPI API, Celery worker, or Celery Beat. Run and deploy those processes using the component instructions and your chosen hosting platform.

## Development and verification

- Frontend setup, linting, and production build: [`next_frontend/README.md`](next_frontend/README.md).
- Backend setup, database migrations, tests, and worker processes: [`python_backend/README.md`](python_backend/README.md).

Run the relevant test suites and production builds before deploying. A successful local build does not replace production configuration review, access-control testing, or end-to-end verification of connected providers.

## Security and operational notes

- Authentication and authorization must be enforced by the backend; frontend route guards are not a security boundary.
- Workspace data and background work must remain scoped to the authenticated owner.
- Keep human approval boundaries enabled for external/customer-facing writes.
- Apply database migrations deliberately and back up production data before schema changes.
- Run a single active Celery Beat scheduler for a given schedule unless the scheduler is explicitly configured for distributed coordination.
- Monitor API, worker, scheduler, database, and Redis health after deployment.

## Documentation

- [Frontend guide](next_frontend/README.md)
- [Backend guide](python_backend/README.md)

This README describes the product and the local development entry point. The component READMEs contain component-specific setup and operational instructions.
