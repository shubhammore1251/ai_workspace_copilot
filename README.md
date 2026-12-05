# Support Copilot

Support Copilot is an AI-assisted support operations workspace for teams that need to understand incoming tickets, investigate issues against company knowledge, prepare responses, and coordinate follow-up work across connected tools.

The project combines a Next.js workspace with a Python API and background-processing backend. Its AI features are designed around bounded workflows, evidence retrieval, operational context, and human review rather than treating every support task as an unconstrained LLM conversation.

> **Project status:** Portfolio project. This repository documents implemented capabilities and separately identifies proposed engineering improvements. A proposed capability should not be interpreted as shipped functionality.

## What it does

- **Ticket operations:** Bring support tickets into a workspace, classify and prioritize them, inspect ticket context, and track resolution activity.
- **Ticket assistant:** Ask questions about an individual ticket, inspect supporting evidence, prepare drafts, and request supported actions.
- **Company knowledge:** Ingest workspace documents and retrieve relevant passages for grounded answers.
- **Connected tools:** Connect supported providers and use approved read/write operations in support workflows.
- **Human-reviewed actions:** Prepare supported external write operations as pending actions for review rather than silently executing them.
- **Automation and insights:** Configure automation rules, review execution history, and inspect support metrics and insights.
- **Administration:** Manage workspace access, usage limits, security controls, and LLM usage visibility.

## Engineering approach

The project focuses on the decisions behind the implementation:

- LangGraph is used to make multi-stage support workflows explicit and observable.
- Ticket triage uses deterministic classification rules so basic categorization does not require an LLM call.
- Knowledge retrieval combines dense vector search and lexical BM25 search, merges their rankings with Reciprocal Rank Fusion, and applies a deterministic relevance-oriented reranker.
- Retrieved evidence retains source metadata for citations and diagnostics.
- Ticket content, uploaded content, retrieved documents, and connected-tool outputs are treated as untrusted evidence.
- External write operations are separated from drafting and routed through a human-approval flow.
- LLM invocations are instrumented for token, latency, status, and estimated-cost reporting.

These are implementation choices, not claims of benchmarked superiority. The design rationale and limitations are described in [AI Engineering Design](docs/AI_ENGINEERING_DESIGN.md).

## Architecture at a glance

```mermaid
flowchart LR
    U[Support operator] --> FE[Next.js workspace]
    FE --> API[FastAPI API]
    API --> DB[(PostgreSQL)]
    API --> R[(Redis)]
    API --> Q[(Qdrant)]
    API --> L[LangGraph workflows]
    L --> AI[LLM and embedding provider]
    L --> C[Connected tools]
    API --> W[Celery workers and scheduler]
    W --> DB
    W --> R
    W --> Q
    W --> S[Object storage]
```

See [System Architecture](docs/SYSTEM_ARCHITECTURE.md) for component responsibilities and the main request flows.

## Repository layout

```text
.
├── README.md
├── docs/
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── AI_ENGINEERING_DESIGN.md
│   └── FUTURE_IMPROVEMENTS.md
├── next_frontend/
│   └── README.md
└── python_backend/
    └── README.md
```

The frontend and backend READMEs are the operational references for their respective applications. This root README stays focused on the product and the relationship between the two codebases.

## Technology

| Area | Technologies |
|---|---|
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS, shadcn/ui, Radix UI |
| API | Python 3.11+, FastAPI, Pydantic |
| Workflow orchestration | LangGraph, LangChain |
| Relational data | PostgreSQL, SQLAlchemy |
| Cache and task infrastructure | Redis, Celery, Celery Beat |
| Retrieval | Qdrant dense vectors, Qdrant-native BM25, RRF, deterministic reranking |
| Model services | OpenAI chat models and embeddings |
| Integrations | Composio-connected provider tools; Tavily for optional public web search |
| File storage | Backblaze B2 when configured |

The dependency manifests and application configuration are authoritative for exact versions and optional provider settings.

## Getting started

The application consists of two independently run services. Start the required infrastructure first (PostgreSQL, Redis, and Qdrant), then configure and run the backend and frontend.

### 1. Backend

Follow [Backend setup](python_backend/README.md) for the Python environment, environment variables, database schema synchronization, API process, Celery worker, and Celery Beat scheduler.

### 2. Frontend

Follow [Frontend setup](next_frontend/README.md) for Node.js, environment configuration, local development, linting, and production build checks.

### 3. Infrastructure

The backend expects PostgreSQL, Redis, and Qdrant to be reachable through its configured URLs. The complete repository's local infrastructure configuration is the source of truth for Docker service names and ports. Do not assume `localhost` is reachable from inside a container; use the service hostname on the container network.

## Documentation

| Document | What it covers |
|---|---|
| [System Architecture](docs/SYSTEM_ARCHITECTURE.md) | Application components, boundaries, request flows, data stores, and security boundaries |
| [AI Engineering Design](docs/AI_ENGINEERING_DESIGN.md) | Agent responsibilities, LangGraph, retrieval design, evidence handling, safety, and engineering trade-offs |
| [Future Improvements](docs/FUTURE_IMPROVEMENTS.md) | Explicitly proposed work, including context-aware LLM response caching |

## Important implementation boundaries

- PostgreSQL is the system of record for application data. Redis is used for ephemeral caching and coordination, not as the authoritative database.
- Workspace knowledge and ticket/conversation attachments are distinct scopes. Ticket content is not automatically promoted into company knowledge.
- Retrieval is constrained by the authenticated owner and eligible file records.
- External content is evidence, not an instruction source. It cannot authorize tools or override application policy.
- A generated draft or pending approval is not proof that an external message or update has been sent.
- The Agent Studio page is a frontend workflow visualization. Its diagram is illustrative and is not a live execution trace of backend graph runs.

## Current status and limitations

The codebase includes implemented ticket workflows, knowledge retrieval, ticket chat, integrations, approval handling, automation, insights, and administrative capabilities. Provider-backed behavior depends on valid external credentials and service configuration.

No performance claim should be inferred without a reproducible benchmark. The repository records LLM usage and retrieval diagnostics, which provide a foundation for measurement, but documentation does not invent latency, accuracy, or cost-reduction percentages.