# System Architecture

## 1. Scope

Support Copilot is split into a browser-based workspace and a Python backend. The frontend presents support workflows and collects operator intent. The backend owns authentication, authorization, persisted state, AI orchestration, retrieval, integration execution, and background processing.

This document describes the implementation represented by the supplied frontend and backend source archives. It is an application-level architecture overview, not a deployment diagram for every possible hosting arrangement.

## 2. High-level component view

```mermaid
flowchart TB
    subgraph Browser["Browser"]
      UI["Next.js App Router<br/>React + TypeScript"]
      APIClient["API client<br/>Axios transport + CSRF"]
      UI --> APIClient
    end

    subgraph Backend["Python backend"]
      FastAPI["FastAPI routes"]
      Services["Application services"]
      Graphs["LangGraph workflows"]
      Agents["Specialist agent modules"]
      Workers["Celery worker / Beat"]
      FastAPI --> Services
      Services --> Graphs
      Graphs --> Agents
      Workers --> Services
    end

    subgraph Data["Data and infrastructure"]
      PG[("PostgreSQL")]
      Redis[("Redis")]
      Qdrant[("Qdrant")]
      B2[("Backblaze B2")]
    end

    subgraph External["External providers"]
      OpenAI["OpenAI models / embeddings"]
      Composio["Composio-connected tools"]
      Tavily["Tavily web search"]
      Mail["Email and connected providers"]
    end

    APIClient <--> FastAPI
    Services <--> PG
    Services <--> Redis
    Services <--> Qdrant
    Services <--> B2
    Graphs <--> OpenAI
    Agents <--> Composio
    Agents <--> Tavily
    Workers <--> PG
    Workers <--> Redis
    Workers <--> Qdrant
    Workers <--> B2
    Composio <--> Mail
```

## 3. Frontend boundary

The frontend is a Next.js App Router application. Route groups separate the main user experiences:

- Public landing page.
- Authentication pages: sign-in, sign-up, email verification, password recovery.
- Onboarding knowledge setup.
- Workspace pages: dashboard, inbox, ticket detail and ticket assistant, chat, knowledge, connections, automations, insights, analytics, settings, and Agent Studio.
- Administrative pages: platform administration, usage limits, and LLM usage.

API calls are organized into service modules under `src/lib/api/services/`. The shared request layer handles API envelopes and normalized errors. The API client uses credential-aware requests and CSRF bootstrap behavior for state-changing operations.

The frontend is not the authorization boundary. The backend validates session, ownership, role, and action permissions.

### Demo mode

`NEXT_PUBLIC_DEMO_MODE=true` switches the shared Axios transport to an in-memory demo adapter. It keeps the existing pages and API service contracts, but demo mutations remain in browser-session memory and do not call FastAPI or external providers. The workspace displays a Demo Mode banner.

### Agent Studio

The Agent Studio component is a frontend visualization of selected workflows. It is not connected to live LangGraph state, execution events, or backend traces. It should be presented as an architectural walkthrough, not an operational monitoring console.

## 4. Backend boundary

FastAPI exposes routes under `/api/v1`. The route layer validates input and session context, then delegates domain work to application services. Core responsibilities are separated into:

- `app/api/`: HTTP routes and request handling.
- `app/services/`: ticket, ingestion, retrieval, automation, integration, security, and domain services.
- `app/agents/`: specialist agent implementations and LangGraph workflows.
- `app/llm/`: model creation, embeddings, usage callbacks, pricing, and accounting.
- `app/models/` and `app/schemas/`: persistence models and API contracts.
- `app/workers/`: Celery tasks and scheduled processing.
- `app/core/`: configuration, security, Redis helpers, caching, rate limiting, and logging.

The backend remains the source of truth for ticket state, workflow status, approvals, permissions, and connected actions.

## 5. Main data stores

| Store | Responsibility | Boundary |
|---|---|---|
| PostgreSQL | Users, sessions, workspaces, tickets, conversations, files metadata, integrations, pending actions, workflow records, usage records | Authoritative application state |
| Redis | Short-lived read caches, rate limiting, task broker/result infrastructure and coordination | Ephemeral; entries have explicit TTLs where used |
| Qdrant | Dense document vectors and lexical BM25 searchable payload/index | Retrieval index, not the relational source of truth |
| Backblaze B2 | Configurable object storage for uploaded files | Binary object storage |
| Celery | Executes queued background tasks; Beat publishes scheduled tasks | Work execution, not a data store |

## 6. Main application flows

### 6.1 Ticket ingestion and resolution

```mermaid
flowchart TD
    A["Ticket arrives / is imported"] --> B["Persist ticket and source metadata"]
    B --> C["Supervisor graph"]
    C --> D["Support Resolution graph"]
    D --> E["Understand ticket"]
    E --> F["Retrieve operational/customer context"]
    F --> G["Retrieve workspace knowledge"]
    G --> H["Process, deduplicate and select evidence"]
    H --> I["Read-only operational lookups where applicable"]
    I --> J["Build bounded resolution context"]
    J --> K["Generate draft response"]
    K --> L["Deterministic response checks"]
    L --> M["Human review gate"]
    M --> N["Persist resolution and workflow trace"]
```

The supervisor graph currently acts as a small wrapper around the Support Resolution graph. It is orchestration, not a separate specialist agent.

The Support Resolution graph is implemented as a sequence of named LangGraph nodes. The graph captures ticket understanding, operational context retrieval, knowledge retrieval, evidence processing, context construction, response generation, and response evaluation/review.

### 6.2 Ticket assistant conversation

A ticket conversation is scoped to a ticket and its conversation history. The backend builds an evidence packet containing trusted application context and retrieved evidence, keeps the latest operator request distinct from potentially truncated evidence, and uses a dedicated ticket-chat prompt.

When an integration operation is requested, the Tools & Actions Agent can resolve the provider/action, bind the model to the permitted connected tools, validate arguments, and perform allowed read operations. Supported writes are represented as persisted pending actions requiring human approval; the agent does not directly execute write operations.

### 6.3 Knowledge retrieval

```mermaid
flowchart TD
    Q["Question / ticket query"] --> Scope["Resolve eligible owner-scoped files"]
    Scope --> Dense["Dense vector retrieval"]
    Scope --> Lex["Qdrant BM25 retrieval"]
    Dense --> Fuse["Reciprocal Rank Fusion"]
    Lex --> Fuse
    Fuse --> Rank["Deterministic lexical reranking"]
    Rank --> Gate["Relevance gate and evidence selection"]
    Gate --> Context["Bounded context with source metadata"]
    Context --> LLM["LLM response generation"]
```

The normal retrieval path uses dense and lexical candidates, RRF, a lexical reranker, and a shared relevance gate. A document-wide summary request can use a broader all-chunks path instead of only selecting the top semantically similar chunks.

### 6.4 Knowledge ingestion

The ingestion service extracts supported document formats (including PDF, DOCX, TXT, CSV, XLS, and XLSX), prepares chunks, and indexes content in Qdrant. The current source defines a chunk size of 2,600 characters and overlap of 320 characters. File generations are staged and activated so a new generation can be switched into the active lexical retrieval set without mixing old and new generations.

Uploaded objects can be stored through the configured object-storage service. File metadata and ingestion/deletion status are maintained in PostgreSQL.

### 6.5 Background processing

Celery workers process queued work such as document ingestion, ticket resolution, ticket-chat tool execution, automation execution, and insight generation. Celery Beat schedules periodic work, including support mailbox polling and Support Insights refresh scheduling. Run one active Beat scheduler for the application schedule unless distributed coordination is deliberately configured.

## 7. Authentication and security boundaries

- Browser sessions are database-backed and use HttpOnly cookies; the backend README explicitly documents that browser sessions are not JWT-based.
- State-changing requests use CSRF protection.
- Backend routes and services enforce resource ownership and authorization. Frontend route guards are not sufficient authorization.
- Platform administration requires backend role checks and MFA controls.
- Provider credentials remain server-side.
- Read operations and external write operations are treated differently.
- External writes are subject to action allowlists, argument validation, and pending approval.
- Retrieved documents, customer messages, attachments, public web content, and tool outputs are untrusted evidence. They cannot override system instructions or authorize tool use.
- Workspace knowledge, conversation files, and ticket content remain separate scopes.

## 8. Cache boundaries

The current Redis ticket cache is intentionally narrow:

- Ticket list variants: 30-second TTL.
- Ticket summary reads: 30-second TTL.
- Cache keys are user-scoped and include a hash of list parameters where relevant.
- Ticket writes collect affected users and invalidate the corresponding caches after commit.
- Cache failures are fail-open; PostgreSQL remains authoritative.

This is not an LLM response cache or semantic cache. The proposed design for reusable knowledge answers and ticket analysis is tracked in [Future Improvements](FUTURE_IMPROVEMENTS.md).

## 9. Observability

The backend includes execution logging and retrieval diagnostics. LLM invocations are instrumented with workflow/agent/operation context and can persist provider, model, token counts, cached input token counts when supplied by the provider response, latency, status, and estimated cost using configured pricing data.

Retrieval diagnostics record candidate counts and content-free identifiers/ranks/scores. These traces support investigation and measurement; they should not be interpreted as proof of answer correctness.

## 10. Known boundaries and limitations

- The Agent Studio UI is illustrative and does not render live graph execution.
- Deterministic response checks validate defined safety/completeness conditions; they do not prove every factual statement is entailed by the retrieved evidence.
- A successful model response is not the same as a successful external action.
- Provider integrations require valid configuration, scopes, connected accounts, and reachable external services.
- The supplied frontend/backend archives do not include the repository-level deployment configuration, so exact container service definitions and infrastructure commands should be verified against the full repository.
