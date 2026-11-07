# Ticket Intelligence and Conversational Chat

## Implemented

- `ticket_external_identifiers` provides an indexed, owner-scoped mapping from provider IDs to internal ticket UUIDs; legacy metadata is scanned once and backfilled when matched.
- `ticket_intelligence` persists a versioned summary, authoritative ticket facts, investigation output, resolution summary, policy references, and vector-index timestamp in PostgreSQL.
- `awc_ticket_intelligence` is a dedicated Chroma collection. Ticket documents are tagged with `ticket_id`, `user_id`, `customer_email`, `kind`, and `version`.
- Ticket indexing runs after the existing Celery resolution workflow has established the final draft/review state. Existing tickets are indexed lazily when intelligence is first requested or ticket chat is opened.
- Ticket reference resolution supports internal UUIDs, multi-segment external IDs, conventional numeric IDs, `triage` and `source_metadata` nested identifier fields, and linked `IntegrationEvent` records. All database resolution is scoped by authenticated `user_id`.
- Supervisor ticket investigation now resolves references without requiring the words `ticket` or `case`, and adds persisted intelligence/vector evidence to its context.
- Existing global ticket list search now also searches serialized triage/source metadata, enabling external ID search. Existing status summary endpoint remains the source for status counts.
- Ticket-specific chat persists conversations and messages in PostgreSQL, loads current ticket facts, customer history, ticket-scoped vector evidence, and policy evidence from the workspace retrieval service when the question needs it.
- Ticket conversation history can be listed and reopened through the new endpoints.
- Ticket intelligence is refreshed after human review and manual send outcomes.

## New endpoints

- `GET /tickets/lookup?reference=<external-or-internal-id>` — resolve an external or internal ticket reference.
- `GET /tickets/{ticket_id}/intelligence` — retrieve persisted intelligence (and initialize it if absent).
- `POST /tickets/{ticket_id}/chat` — ticket-scoped conversational assistant. Body: `{"message":"...", "conversation_id": null}`. Requires the existing session and CSRF protections.
- `GET /tickets/{ticket_id}/conversations` — list saved conversations.
- `GET /tickets/{ticket_id}/conversations/{conversation_id}` — load a saved conversation and messages.

The existing `GET /tickets?search=...` supports external identifiers in triage/source metadata; `GET /tickets/summary` continues to provide status counts.

## Data authority and isolation

- PostgreSQL remains authoritative for ticket status, ownership, identifiers, dates, customer email, resolution state, and customer history.
- Chroma is used only for semantic evidence retrieval. Retrieval filters include both `ticket_id` and `user_id`.
- Workspace policy retrieval uses the existing owner-scoped hybrid retrieval service. Policy documents are not copied into ticket records.
- The assistant is advisory only. Ticket chat does not approve, resolve, send, or execute actions.
- `support_tickets` has no `workspace_id`; this implementation preserves the existing user ownership boundary instead of inventing a workspace column.

## Deployment

1. Install dependencies from `pyproject.toml` (including `langgraph`, `langchain-core`, `langchain-chroma`, `chromadb`, `psycopg`).
2. Run `alembic upgrade head`.
3. Ensure PostgreSQL, Redis/Celery worker, `OPENAI_API_KEY`, and the configured Chroma persistence volume are available.
4. Restart API and worker processes.
5. Existing tickets are indexed lazily when their intelligence endpoint or ticket chat is first used. New tickets are indexed after their resolution workflow.

## Verification limitations

- Python compilation and focused ticket-intelligence unit tests are run in the packaging environment.
- Full supervisor/chat tests require the project's LangGraph/LangChain dependencies, which are not installed in the packaging environment.
- Live PostgreSQL migration, Chroma embedding/indexing, model calls, and end-to-end API execution require the deployment environment and credentials; they are not claimed as verified here.
