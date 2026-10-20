# Backend Documentation Index

This directory documents the backend architecture, design decisions, implementation status, and extension procedures.

## Start here

- [`../README.md`](../README.md) — install, configure, start, and verify the backend.
- [`PROJECT_SPEC.md`](PROJECT_SPEC.md) — architecture, agent responsibilities, file/task flows, and security boundaries.
- [`IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md) — implemented areas and outstanding verification/limitations.
- [`DECISIONS.md`](DECISIONS.md) — durable architecture decisions.
- [`COMPOSIO_TOOLKIT_GUIDE.md`](COMPOSIO_TOOLKIT_GUIDE.md) — step-by-step instructions for adding a toolkit such as Google Docs.

## Request and agent flow

### Chat

1. The authenticated client calls the conversation API.
2. `app/services/chat_service.py` validates conversation ownership and saves the user message.
3. `app/agents/supervisor/graph.py` invokes the LangGraph workflow.
4. `app/agents/supervisor/nodes.py` routes the request. The workflow can use the Knowledge Agent, Data Analyst Agent, Tools & Actions Agent, or general response node.
5. Knowledge retrieval is implemented by `app/services/retrieval_service.py`: eligible user-owned file chunks are retrieved from ChromaDB and the SQLite BM25 index, fused, reranked, and assembled into bounded context and citations.
6. The specialist result and retrieval context are passed to the final chat model, and the assistant response is persisted.

### Task API

1. `POST /api/v1/tasks` creates a queued task.
2. `POST /api/v1/tasks/{task_id}/run` invokes the same supervisor workflow and persists the result/status/events.
3. A supported external write becomes a `waiting_for_approval` task containing a bounded action plan.
4. Approval/rejection endpoints record the decision. Approved writes are revalidated against the allowlist and then attempted through the Composio service. Provider execution is an external side effect and cannot be transactionally atomic with PostgreSQL.

### File, image, and audio flow

1. `POST /api/v1/files` validates the uploaded content, writes the original to Backblaze B2, and creates a user-owned `FileRecord` with `pending` ingestion status.
2. `POST /api/v1/files/{file_id}/ingest` downloads the original from B2 and calls the document ingestion service.
3. Text PDFs use `pypdf`; DOCX uses `python-docx`; CSV/XLSX use the tabular loaders. Images call the configured OpenAI vision model; audio calls the configured OpenAI transcription model.
4. The extracted text is persisted in `FileExtraction` where applicable, split into overlapping text chunks, embedded with the configured OpenAI embedding model, and indexed in ChromaDB and the BM25 index.
5. `GET /api/v1/files/{file_id}` reports processing status; `GET /api/v1/files/{file_id}/extraction` returns owner-scoped extraction status/text.
6. Chat retrieval uses only active, completed, user-owned files. The Data Analyst can separately load structured data for supported analysis.

Image/audio are converted to searchable text before embedding in the current architecture; raw image/audio vectors are not stored. Ingestion is synchronous in this version, so production-scale processing needs a queue/worker and operational retry strategy.

## Main code map

| Area | Main files |
|---|---|
| API startup and routing | `app/main.py`, `app/api/routes.py` |
| Authentication and request security | `app/api/auth.py`, `app/api/dependencies.py`, `app/core/security.py` |
| Chat and conversation persistence | `app/api/conversations.py`, `app/services/chat_service.py`, `app/services/conversation_service.py` |
| Supervisor and specialists | `app/agents/supervisor/`, `app/agents/knowledge/`, `app/agents/data_analyst/`, `app/agents/tools_agent/` |
| Tool allowlist and capabilities | `app/tools/registry.py` |
| Composio OAuth and connection records | `app/api/connectors.py`, `app/services/composio_client.py`, `app/models/connector_connection.py` |
| Composio discovery and invocation | `app/services/composio_tool_service.py`, `tools/gmail_tools.py`, `tools/drive_tools.py` |
| File APIs and storage | `app/api/files.py`, `app/services/b2_storage.py` |
| Extraction, chunking, and indexing | `app/services/media_extraction.py`, `app/services/document_ingestion.py` |
| Hybrid retrieval | `app/services/retrieval_service.py`, `app/services/retrieval/` |
| Tasks and approvals | `app/api/tasks.py`, `app/services/task_service.py`, `app/models/task.py` |
| Database schema and migrations | `app/models/`, `alembic/` |
| Tests | `tests/` |

## Technologies

- FastAPI and Pydantic for HTTP APIs and schemas
- SQLAlchemy 2.x, PostgreSQL, and Alembic for relational data and migrations
- Opaque server-side sessions, Argon2id password hashing, CSRF protection, and Origin validation
- LangGraph and LangChain for bounded agent orchestration and tool calling
- OpenAI chat, vision, transcription, and embedding models
- ChromaDB for dense-vector retrieval and a persistent SQLite FTS5/BM25 index for lexical retrieval
- Backblaze B2 for original file storage
- Tavily (optional) for public web search; `httpx` and BeautifulSoup for bounded public-page reading
- Composio for connected-account OAuth and provider actions
- pandas/NumPy, pypdf, python-docx, openpyxl, Pillow, and mutagen for supported file processing

## Test and release gate

Before frontend integration:

1. Install dependencies in the backend virtual environment with `python -m pip install -e ".[dev]"`.
2. Configure a test PostgreSQL database and apply `alembic upgrade head`.
3. Run `python -m compileall -q app tools` and `pytest -q`.
4. Run authenticated API tests for chat, tasks, uploads, ingestion status, retrieval, approval/rejection, and connectors.
5. Run live-provider smoke tests separately with disposable/test accounts for OpenAI, B2, Tavily, and Composio. Do not treat mocked tests as proof of live integration.
6. Verify ownership isolation, CSRF/Origin behavior, approval boundaries, and failure recovery.

The full end-to-end flow is not considered complete until these checks pass in the configured environment.
