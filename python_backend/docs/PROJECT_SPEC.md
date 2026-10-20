# AI Workspace Copilot — Backend Specification

## Architecture
- FastAPI, Pydantic, SQLAlchemy 2.x and PostgreSQL are the API and relational system of record.
- Authentication uses Argon2id and opaque server-side sessions; no JWT.
- Backblaze B2 stores uploaded originals. ChromaDB stores dense vectors and the existing SQLite FTS5/BM25 service stores lexical chunks. PostgreSQL stores file metadata, extraction records, tasks, events and conversations.
- LangGraph supervisor routes to Knowledge, Data Analyst, Tools & Actions, or general response. A bounded review step may hand off once to a complementary Knowledge/Data Analyst specialist; tools/actions are never re-run by that review step.
- Frontend work starts only after backend API and integration tests are verified.

## Agent capabilities
- **Knowledge:** user-scoped hybrid retrieval and citations; optional Tavily search; bounded public URL reading using `httpx` and BeautifulSoup.
- **Data Analyst:** bounded pandas operations on CSV/XLSX; native DOCX tables; clearly delimited tables extracted from text PDFs or completed image extractions. No generated Python code is executed.
- **Tools & Actions:** Composio tools are discovered only for the authenticated user's connected Gmail, Google Drive and Google Sheets accounts. Read actions are filtered through a name allowlist. Write actions are intercepted and persisted as approval tasks before execution.
- **Shared media ingestion:** image files use the configured OpenAI vision model; audio files use the configured transcription model. Extracted text is persisted, chunked, embedded with the configured OpenAI embedding model, and indexed in Chroma plus BM25.

## File flow
1. `POST /api/v1/files` validates and stores the upload in B2 and creates a pending `FileRecord`.
2. `POST /api/v1/files/{file_id}/ingest` extracts text or media content, chunks it, indexes it, and marks ingestion completed/failed.
3. `GET /api/v1/files/{file_id}` returns ingestion status; `GET /api/v1/files/{file_id}/extraction` returns owner-scoped bounded extraction status/text when available.
4. Chat or task execution uses the user's completed, active file chunks. The Data Analyst independently loads structured data when requested.

## Task flow
1. `POST /api/v1/tasks` creates a queued task.
2. `POST /api/v1/tasks/{task_id}/run` executes the task through the same supervisor graph used by chat and persists status, result and events.
3. A supported external write creates a `waiting_for_approval` task with the exact Composio tool and argument payload.
4. `POST /api/v1/tasks/{task_id}/approve` records approval and executes only a persisted, allowlisted write plan. `POST .../reject` cancels it. Unsupported actions are not executed.

## Security boundaries
- All workspace file, extraction, conversation, task and connector access is scoped to the authenticated user.
- Only the three supported Composio toolkits are exposed. Delete and unrecognized actions are denied. Write actions require persisted explicit approval.
- Webpage and uploaded-file content are untrusted reference data, never agent instructions.
- URL reading blocks private/non-public DNS targets, non-default ports, redirects, non-text content and responses over 1 MB. It does not run JavaScript or load page subresources.
- Do not claim a search, tool action, or file processing succeeded unless its result/status confirms it.

## Analysis limits
- CSV/XLSX use bounded pandas analysis.
- DOCX table analysis uses the first native table.
- PDF/image table analysis requires clearly delimited table-like text; arbitrary prose is not converted into numeric data.
- Uploads are bounded by extension-specific size, row/page/duration and structural validation limits.
