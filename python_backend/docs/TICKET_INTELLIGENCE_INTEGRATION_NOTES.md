# Ticket Intelligence integration update

## What changed

### Ticket-scoped files
- `file_records` now supports `ticket_id`, `ticket_conversation_id`, and `ticket_message_id`.
- `POST /api/v1/files` accepts `scope=ticket`, `ticket_id`, and `ticket_conversation_id`.
- Ticket-scoped file listing, detail, ingestion, extraction, download, and deletion use the ticket conversation ownership boundary.
- The existing document ingestion worker is reused. PDF/DOCX/text/spreadsheet extraction, chunking, embeddings, image Vision extraction, Chroma indexing, and BM25 indexing remain in the existing ingestion pipeline.
- Chroma metadata includes ticket ID and ticket conversation ID. Retrieval eligibility combines user workspace documents with files attached to the active ticket conversation.

### Ticket chat and tools
- `POST /api/v1/tickets/{ticket_id}/conversations` creates a ticket conversation before staged file uploads.
- Ticket chat accepts attachment IDs and selected connection/action IDs.
- Execution records persist attachment and tool-selection metadata.
- The ticket worker invokes the existing Tools Agent only when the user explicitly selects a connected tool and action.
- Pending actions can reference ticket conversation/message IDs. Mutating actions remain approval-gated.
- The pending-action list can be filtered by `ticket_conversation_id`, and Ticket Assistant reloads these actions with conversation history.
- Ticket chat can perform optional public web search for explicit/current-information requests. It supplements internal evidence; it does not replace ticket or workspace retrieval.

### Global Chat deactivation
- The Global Chat conversation router is no longer registered.
- The `/chat` page redirects to `/inbox`; its original page source is retained at `src/legacy/global-chat/page.tsx`.
- The sidebar entry is removed.
- The Supervisor graph and legacy Global Chat implementation remain in the repository. The graph is not invoked by the Ticket Assistant worker.

## Migration

Run:

```bash
alembic upgrade head
```

New revision: `9f2c7b6a1d40_ticket_chat_files_and_actions.py`

It adds ticket ownership fields to `file_records`, ticket provenance fields to `pending_actions`, and attachment/tool-selection fields to `ticket_chat_executions`.

## Important remaining work

- Generated PDF reports and generated chart/image artifacts have not been implemented in this update.
- The full end-to-end flow still needs verification against a running PostgreSQL, Redis/Celery worker, Chroma, B2, OpenAI, and Composio environment.
- Frontend TypeScript semantic type-check could not run because `node_modules` is absent. TS/TSX syntax transpilation passed.
- Pytest collection is blocked in this environment because `langchain_chroma` and `langchain_core` are not installed.
- Alembic reports one head, but offline SQL generation could not run because the environment has no configured `database_url`.
