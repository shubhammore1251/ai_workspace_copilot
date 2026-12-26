# Support Copilot — Python Backend

The backend is the application and AI execution layer for Support Copilot. It provides the HTTP API, authentication and authorization, ticket operations, knowledge ingestion and retrieval, LangGraph workflows, connected integrations, automation execution, insights, and background processing.

For the product overview, see the [root README](../README.md). For the frontend, see the [Next.js README](../next_frontend/README.md). For architecture and design rationale, see [System Architecture](../docs/SYSTEM_ARCHITECTURE.md) and [AI Engineering Design](../docs/AI_ENGINEERING_DESIGN.md).

## Stack

- Python 3.11+
- FastAPI and Pydantic
- SQLAlchemy 2.x and PostgreSQL
- Redis
- Inngest for durable ticket-chat execution
- Inngest for all background and scheduled jobs
- LangGraph and LangChain
- Qdrant dense vector search and Qdrant-native BM25
- OpenAI chat models and embeddings
- Composio-connected tools
- Tavily for optional public web search
- Backblaze B2 object storage when configured

Exact dependencies are defined in `pyproject.toml`.

## Code organization

```text
app/
├── agents/
│   ├── triage/                 # Deterministic ticket triage agent
│   ├── knowledge/              # Workspace evidence planning and retrieval
│   ├── tools_agent/            # Connected provider actions
│   └── graphs/
│       ├── supervisor/         # Ticket-ingestion orchestration
│       └── support_resolution/ # Ticket resolution workflow and nodes
├── api/                        # FastAPI routes and dependencies
├── core/                       # Config, security, Redis, cache, logging
├── db/                         # SQLAlchemy session and schema sync
├── llm/                        # Model clients, embeddings, usage and pricing
├── models/                     # SQLAlchemy models
├── schemas/                    # Pydantic request/response schemas
├── services/                   # Domain, retrieval, ingestion and integration logic
└── workers/                    # Background job logic, run by Inngest functions
```

## Requirements

- Python 3.11+
- PostgreSQL
- Redis
- Qdrant
- Provider credentials for the model, integration, email, and storage features being used

The full repository's local infrastructure configuration defines the Docker service names and ports. When the backend runs inside a container network, use the infrastructure service hostname rather than `localhost`.

## Local setup

From this directory:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Create an untracked `.env` file. Configuration is loaded from `app/core/config.py`. At minimum, configure the database, Redis, frontend origins, CSRF secret, and secure-cookie behavior. Add provider credentials for the features you enable.

Common settings include:

- `DATABASE_URL`
- `REDIS_URL`
- `FRONTEND_ORIGINS`
- `CSRF_SECRET_KEY`
- `SECURE_COOKIES`
- OpenAI API/model configuration
- Qdrant URL/API key/vector size
- Composio auth configuration
- Tavily API key when public web search is enabled
- SMTP and support-mailbox polling settings
- Backblaze B2 storage settings
- Administrator bootstrap and MFA settings

Use `app/core/config.py` as the source of truth for exact names, defaults, and validation. Never commit `.env`, API keys, OAuth credentials, database passwords, SMTP passwords, storage keys, or administrator secrets.

## Run the backend processes

Run each process from this directory in a separate terminal.

```bash
# FastAPI API
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Inngest Dev Server (separate terminal; API must already be running)
npx --yes --ignore-scripts=false inngest-cli@latest dev \\
  --no-discovery --host 0.0.0.0 \\
  -u http://127.0.0.1:8000/api/inngest
```

Useful local endpoints:

- Health: <http://127.0.0.1:8000/api/v1/health>
- OpenAPI: <http://127.0.0.1:8000/docs>

Disable or restrict interactive API documentation in production if it is not intended to be public.

## Database schema management

The repository documents custom Python schema synchronization scripts as the development schema-management workflow. Do not assume that standard Alembic upgrade commands are the supported procedure for this project.

Inspect proposed changes:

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

A separate development reset script is available:

```bash
python -m scripts.reset_dev_schema --confirm
```

Review schema changes and back up important data before destructive operations. Do not run development reset commands against production data.

## Main backend capabilities

- Database-backed sessions, email verification, password recovery, CSRF protection, and session revocation.
- Workspace-scoped conversations and asynchronous chat executions.
- File and URL ingestion with document extraction and Qdrant indexing.
- Hybrid knowledge retrieval using dense vectors, BM25, RRF, and deterministic reranking.
- Ticket ingestion, deterministic triage, duplicate detection, ticket intelligence, and ticket-scoped assistant conversations.
- LangGraph support-resolution workflow with evidence processing, response generation, evaluation, and human review.
- Connected provider integrations and read-only tool operations.
- Pending approval records for supported external writes.
- Automation rules and execution history.
- Support mailbox polling, dashboard metrics, Support Insights, and platform administration.
- LLM/embedding usage tracking and estimated-cost reporting.

## AI architecture

### Specialist responsibilities

- **Triage Agent:** delegates to the shared deterministic ticket classifier. It does not require a chat-model call in the current implementation.
- **Knowledge Agent:** retrieves workspace evidence and uses a structured LLM evidence plan to decide whether focused public web search is needed.
- **Tools & Actions Agent:** uses the current user's connected tool set to interpret requests and prepare actions. Allowed reads may run; supported writes become pending approvals and are not directly executed by the agent.

The Supervisor and Support Resolution graphs are workflow orchestrators, not additional agents. The Support Resolution graph uses a dedicated ticket-resolution retrieval service; it should not be described as simply calling the standalone Knowledge Agent.

### Retrieval pipeline

The current retrieval path is:

1. Resolve eligible active files within the authenticated user's workspace or conversation/ticket scope.
2. Retrieve dense vector candidates from Qdrant.
3. Retrieve lexical BM25 candidates from Qdrant.
4. Merge ranked candidates using Reciprocal Rank Fusion (default `rrf_k=60`).
5. Apply deterministic lexical reranking and relevance filtering.
6. Deduplicate and validate evidence while retaining source/citation metadata.
7. Assemble bounded context for the model.

Ticket retrieval can build up to three deterministic query variants from the ticket subject and body, then merge query rankings. This is not an LLM query-rewriting step.

### Document ingestion

The ingestion service supports PDF, DOCX, TXT, CSV, XLS, and XLSX extraction. The current chunk configuration in `app/services/document_ingestion.py` is 2,600 characters with 320 characters of overlap. Qdrant stores dense vectors and the lexical index. BM25 generations are staged and activated by payload state.

For Qdrant-native BM25, the backend README's migration utility is:

```bash
python tools/migrate_qdrant_bm25.py
```

The source requires Qdrant Server 1.20.0+ and `qdrant-client` 1.20.0+. Confirm the target collection and back up important data before running indexing operations.

## Authentication and authorization

Browser sessions are database-backed and use HttpOnly cookies; this application does not use JWT as its browser-session mechanism. State-changing requests use CSRF protection.

Every resource lookup and background operation must verify ownership and authorization on the backend. A client-provided identifier is not authorization. Platform administration requires backend role checks and MFA controls. Frontend route guards are a usability feature, not a security boundary.

## Integrations and external actions

Provider accounts and credentials are managed server-side. Keep provider tokens and secrets out of the frontend.

Distinguish:

- Read operations, which may be executed when relevant and allowed.
- Draft generation, which prepares content but does not send it.
- Pending write actions, which are persisted for human approval.
- Completed provider operations, which require a successful provider result.

The support-inbound Gmail connection is separate from general Gmail tool connections. The mailbox polling worker processes enabled support-inbound mailboxes.

## Background processing

Inngest currently handles ticket-chat execution, including AI action drafts. The event contains only the execution ID; draft instructions and generated draft content are kept in short-lived Redis keys and are not persisted in PostgreSQL, the conversation transcript, or Inngest step output.

All background and scheduled jobs run through Inngest inside the API process; no worker or scheduler process is needed.

- Local: run the Inngest Dev Server. If the API cannot reach it on `localhost:8288` (for example in Docker), set `INNGEST_DEV` to the Dev Server URL.
- Production: set `ENVIRONMENT=production`, `INNGEST_SIGNING_KEY` and `INNGEST_EVENT_KEY`, then sync `https://<your-api>/api/inngest` in Inngest.
- Remove any `PROCESS_TYPE=worker`, `beat` or `worker-beat` services.

When the API runs in Docker and the Inngest Dev Server runs on the host, configure the API container with `INNGEST_DEV=http://host.docker.internal:8288` and a host-gateway mapping for `host.docker.internal`. Keep Redis reachable from the API process.

## Redis cache boundaries

The current ticket read cache is implemented in `app/services/ticket_cache_service.py`:

- Ticket list variants use a 30-second TTL.
- Ticket summary reads use a 30-second TTL.
- Cache keys are user-scoped; list keys include a canonical hash of request parameters.
- SQLAlchemy session events collect affected ticket owners and invalidate their caches after commit.
- Cache failures fail open so PostgreSQL remains authoritative.

This is not an LLM response cache or semantic RAG cache. The proposed context-aware response cache is documented separately as future work in [`docs/FUTURE_IMPROVEMENTS.md`](../docs/FUTURE_IMPROVEMENTS.md).

## LLM usage and cost visibility

`UsageContext` associates model/embedding calls with workflow, agent, operation, and optional user/ticket/conversation/execution identifiers. The usage layer records available token counts, latency, status, provider/model, and estimated cost when matching pricing data is configured.

Usage records support analysis; estimated cost depends on the pricing configuration and provider-reported usage metadata.

## Tests and quality checks

Run from this directory:

```bash
pytest -q
python -m compileall -q app tools scripts
```

Provider-backed tests may require credentials and reachable external services. Unit tests and compilation do not replace end-to-end validation of OAuth, email polling, object storage, Redis, Inngest, Qdrant, and model-provider calls.

## Operations and security

- Keep PostgreSQL, Redis, and Qdrant private.
- Serve the frontend and API over HTTPS in production.
- Configure exact allowed frontend origins and validate cookie settings.
- Restrict object-storage access.
- Review API, worker, and scheduler logs for accidental disclosure of secrets or customer content.
- Rotate any secret that may have been exposed.
- Do not treat retrieved evidence as trusted instructions.

## Related documentation

- [Root README](../README.md)
- [System Architecture](../docs/SYSTEM_ARCHITECTURE.md)
- [AI Engineering Design](../docs/AI_ENGINEERING_DESIGN.md)
- [Future Improvements](../docs/FUTURE_IMPROVEMENTS.md)
