# Support Copilot

Support Copilot is an AI-assisted support operations workspace for managing support tickets, working with company knowledge, investigating issues, preparing responses, coordinating integrations, and automating support workflows. It is designed to help support teams work more efficiently while keeping customer-facing actions under human control.

## Product capabilities

- **Ticket operations:** ingest, search, triage, classify, detect duplicates, and manage support tickets.
- **Knowledge assistance:** ingest company files and URLs, retrieve relevant evidence, and produce source-grounded answers.
- **AI-assisted investigation:** use ticket and customer context to investigate issues and prepare suggested resolutions.
- **Human-reviewed actions:** review, edit, approve, or reject proposed external actions before execution.
- **Integrations:** connect supported services such as Gmail, Slack, and HubSpot, along with other providers supported by the backend.
- **Workflow automation:** configure supported event-driven rules and review execution history.
- **Operational insights:** view ticket trends, operational metrics, and AI activity.
- **Administration:** manage platform-level security and monitor model usage.

## Technology stack

| Layer | Technologies |
|---|---|
| Web application | Next.js App Router, React, TypeScript |
| UI | Tailwind CSS, shadcn/ui, Radix UI |
| API | Python, FastAPI, Pydantic |
| Data access | SQLAlchemy |
| Database | PostgreSQL |
| Background processing | Celery, Celery Beat, Redis |
| AI orchestration | LangGraph, LangChain, OpenAI |
| Knowledge retrieval | Chroma, SQLite FTS5/BM25, reranking |
| Integrations | Composio and provider APIs |
| Optional object storage | Backblaze B2 |

Exact frontend dependency versions are recorded in `next_frontend/package-lock.json`. Python dependency declarations are maintained in `python_backend/pyproject.toml`; this repository snapshot does not include a Python lockfile, so transitive Python dependency resolution may vary between image builds until one is added.

## Architecture

The application is split into a Next.js frontend and a Python backend. The backend runs as three independent processes:

- **API:** serves the application REST API.
- **Celery worker:** executes asynchronous jobs.
- **Celery Beat:** schedules periodic jobs for workers to execute.

PostgreSQL stores application data. Redis is used by Celery and related backend services. In local Docker development, Docker Compose runs PostgreSQL, Redis, the API, the worker, and Beat. Adminer is available as an optional development-only tool.

```text
Browser
  |
  v
Next.js frontend
  |
  v
FastAPI API ---------------- PostgreSQL
  |
  +------------------------- Redis
                                ^
                                |
                         Celery worker
                                ^
                                |
                          Celery Beat
```

## Repository layout

```text
.
├── README.md
├── docker-compose.yml
├── .env.example
├── .github/
│   └── workflows/
│       └── publish-backend-image.yml
├── next_frontend/
│   ├── README.md
│   ├── package.json
│   └── package-lock.json
└── python_backend/
    ├── README.md
    ├── Dockerfile
    ├── pyproject.toml
    ├── app/
    ├── scripts/
    ├── tests/
    └── tools/
```

## Prerequisites

### Docker-based setup (recommended)

- Git
- Docker Desktop on Windows/macOS, or Docker Engine and the Docker Compose plugin on Linux

Docker Compose runs the backend runtime and infrastructure in containers. You do not need to install Python, PostgreSQL, or Redis directly on the host for this workflow.

### Running services directly on the host

- Node.js and npm (use a Node.js version compatible with the Next.js version in `next_frontend/package.json`)
- Python 3.11+
- PostgreSQL 17
- Redis 7
- Provider credentials for the AI and integrations you want to enable

## Quick start: run the full backend with Docker Compose

### 1. Clone the repository

```bash
git clone <repository-url>
cd <repository-directory>
```

### 2. Configure environment files

Create a root `.env` file beside `docker-compose.yml`. It is used by Docker Compose for infrastructure and container configuration:

```dotenv
POSTGRES_DB_PASSWORD=replace-with-a-strong-url-safe-password
DOCKER_DATABASE_URL=postgresql+psycopg://awc_user:replace-with-a-strong-url-safe-password@postgres:5432/ai_workspace_copilot
CELERY_WORKER_CONCURRENCY=2
```

Create `python_backend/.env` for backend application settings and provider credentials. At minimum, configure the values required by your environment, including:

```dotenv
DATABASE_URL=postgresql+psycopg://awc_user:replace-with-a-strong-local-password@postgres:5432/ai_workspace_copilot
REDIS_URL=redis://redis:6379/0
FRONTEND_ORIGINS=http://localhost:3000
CSRF_SECRET_KEY=replace-with-a-long-random-secret
SECURE_COOKIES=false
```

Use a URL-safe password for this example, or percent-encode reserved URL characters in the connection URL. Add provider credentials only for features you intend to use, such as `OPENAI_API_KEY`, Composio, Tavily, SMTP, or object storage credentials. The Docker Compose configuration overrides `DATABASE_URL` and `REDIS_URL` for the containers so they connect to the Compose services by service name.

Never commit either real `.env` file. Use separate, strong credentials for production.

### 3. Start the backend stack

From the repository root:

```bash
docker compose up -d --build
```

This starts PostgreSQL, Redis, FastAPI, the Celery worker, and Celery Beat. The database and Redis data are stored in named Docker volumes so they survive container recreation.

To include Adminer for local database inspection:

```bash
docker compose --profile dev-tools up -d --build
```

Adminer is available at <http://127.0.0.1:8080>. Connect using:
- System: PostgreSQL
- Server: `postgres`
- Username: `awc_user`
- Password: the value of `POSTGRES_DB_PASSWORD`
- Database: `ai_workspace_copilot`

### 4. Start the frontend

In a separate terminal:

```bash
cd next_frontend
npm ci
```

Create `next_frontend/.env.local`:

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
NEXT_PUBLIC_SITE_URL=http://localhost:3000
```

Start the development server:

```bash
npm run dev
```

Open <http://localhost:3000>.

### 5. Verify and manage services

- API health: <http://127.0.0.1:8000/api/v1/health>
- API documentation: <http://127.0.0.1:8000/docs>

Useful Compose commands:

```bash
# List running services
docker compose ps

# Follow logs from all services
docker compose logs -f

# Follow logs for one service
docker compose logs -f api
docker compose logs -f celery-worker
docker compose logs -f celery-beat

# Restart the stack
docker compose restart

# Stop containers (named data volumes are retained)
docker compose down

# Stop containers and delete named volumes (DELETES local database/Redis data)
docker compose down -v
```

Do not use `docker compose down -v` unless you intentionally want to delete local persisted data.

## Run the backend without Docker

This option is useful when developing Python code directly on the host. PostgreSQL and Redis must still be running and reachable. You can start those two dependencies using the root Compose file:

```bash
# From the repository root
docker compose up -d postgres redis
```

Then prepare the Python environment:

```bash
cd python_backend
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

On Windows PowerShell, activate the virtual environment with:

```powershell
.venv\Scripts\Activate.ps1
```

Create `python_backend/.env` and set host-accessible connection URLs. For example, when using the root Compose infrastructure with the published localhost ports:

```dotenv
DATABASE_URL=postgresql+psycopg://awc_user:your-password@127.0.0.1:5432/ai_workspace_copilot
REDIS_URL=redis://127.0.0.1:6379/0
FRONTEND_ORIGINS=http://localhost:3000
CSRF_SECRET_KEY=replace-with-a-long-random-secret
SECURE_COOKIES=false
```

Run each backend process in a separate terminal, from `python_backend/` with the virtual environment activated:

```bash
# Terminal 1: FastAPI API
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2: Celery worker
celery -A app.workers.celery_app.celery_app worker --loglevel=info

# Terminal 3: Celery Beat (one active scheduler instance)
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

The API health and documentation URLs are the same as in the Docker setup.

## Database schema management

The backend uses its project-specific Python schema synchronization and reset scripts for development schema changes. Follow the backend guide; do not use Alembic commands for this project.

From `python_backend/`, inspect pending schema changes:

```bash
python -m scripts.sync_dev_schema
```

Apply non-destructive changes:

```bash
python -m scripts.sync_dev_schema --apply
```

Destructive changes require explicit opt-in:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

Reset the development schema only when you intentionally want to reset it:

```bash
python -m scripts.reset_dev_schema --confirm
```

Review schema changes carefully and back up important data before destructive operations. Never run the development reset command against production data.

## Backend image publishing and production deployment

The workflow at `.github/workflows/publish-backend-image.yml` builds the backend Docker image and publishes it to GitHub Container Registry (GHCR) when its configured push or tag triggers run. Pull requests build the image for validation without publishing it.

The image is built from `python_backend/Dockerfile`. The published image contains the Python runtime, installed backend dependencies, and backend application code. It does not contain your local `.env` files; runtime configuration and secrets must be supplied by the deployment environment.

### Release images

Create and push a version tag to publish a release image:

```bash
git tag v1.0.0
git push origin v1.0.0
```

The image name follows this pattern:

```text
ghcr.io/<github-owner>/<repository-name>-backend:v1.0.0
```

Use a release tag (or immutable commit-SHA tag) when deploying production. Do not rely on a moving tag such as `latest` for production deployments. Keep the GHCR package visibility and access permissions aligned with your deployment environment.

### Production services

A typical single-VPS deployment runs the API, Celery worker, Celery Beat, PostgreSQL, and Redis as separate containers. Use the same backend image for the API and both Celery processes, overriding the container command for each process. Supply production secrets at runtime through a protected environment file or secret manager.

Production checklist:

- Keep PostgreSQL and Redis on a private Docker network; do not publish their ports publicly.
- Do not run Adminer as a public production service.
- Use strong, unique production secrets and secure cookie settings.
- Configure exact frontend origins and HTTPS.
- Persist PostgreSQL data and establish automated off-server backups.
- Run exactly one active Celery Beat scheduler for the schedule unless distributed coordination is configured.
- Pin the deployed backend image to a release version or commit SHA.
- Monitor API, worker, Beat, PostgreSQL, and Redis health and logs.

The current Compose file is intended for local development. Review and provide a production-specific Compose configuration and deployment secrets before using it on a public VPS.

## Environment and secret handling

- Keep root `.env`, `python_backend/.env`, and `next_frontend/.env.local` out of Git.
- Commit example files with placeholder values, never real credentials.
- Never put private backend credentials in `NEXT_PUBLIC_*` variables; those values are exposed to browser code.
- Rotate any secret that is accidentally committed or shared.
- Keep production database and Redis endpoints private.

## Quality checks

Frontend, from `next_frontend/`:

```bash
npm run lint
npm run build
```

Backend, from `python_backend/` with its virtual environment activated:

```bash
pytest -q
python -m compileall -q app tools scripts
```

Provider-backed tests may require credentials and access to external services. Passing unit tests and builds does not replace end-to-end verification of integrations, email delivery, storage, background jobs, and production security settings.

## Further documentation

- [Frontend development guide](next_frontend/README.md)
- [Backend development guide](python_backend/README.md)