# Background chat execution

Chat message submission is now asynchronous. The API persists the user message and
an `agent_executions` row in PostgreSQL, then dispatches a Celery task. The worker
runs the existing supervisor/specialist workflow and persists the assistant
message, citations, execution metadata, and terminal status in PostgreSQL.

PostgreSQL is authoritative for execution state. Redis is the Celery broker and
result backend; clients must not rely on Celery result storage to recover a chat.

## Schema

The `AgentExecution` SQLAlchemy model is registered in `app.models`. Apply the
development schema using the project's reviewed schema-sync workflow:

```bash
python -m scripts.sync_dev_schema
```

Review the proposed changes. Then apply the ordinary additive changes:

```bash
python -m scripts.sync_dev_schema --apply
```

No destructive schema operation is required.

## Start the services locally

Start Redis from the repository root (or the directory containing the active
Compose file):

```bash
docker compose up -d redis
```

Set the backend `.env` value for a locally running API and worker:

```env
REDIS_URL=redis://localhost:6379/0
```

Start the API:

```bash
uvicorn app.main:app --reload
```

In a second terminal, from `python_backend/` with the same virtual environment:

```bash
celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

The API and worker must use the same database and Redis URLs.

## API contract

### Submit a message

`POST /api/v1/conversations/{conversation_id}/messages`

The endpoint returns HTTP `202 Accepted`:

```json
{
  "execution_id": "uuid",
  "conversation_id": "uuid",
  "status": "queued",
  "user_message": {},
  "created_at": "timestamp"
}
```

The request still requires the existing session cookie and CSRF header.

### List executions (for refresh/recovery)

`GET /api/v1/conversations/{conversation_id}/executions?limit=20&offset=0`

Returns recent execution records, including queued/running executions, so the
frontend can recover polling after a refresh.

### Read execution status/result

`GET /api/v1/conversations/{conversation_id}/executions/{execution_id}`

Possible statuses: `queued`, `running`, `completed`, `failed`.

When completed, the response contains `assistant_message`, `citations`, and
`execution`. When failed, `error` contains a safe error message. The endpoint
checks user and conversation ownership.

Clients should poll this endpoint while status is `queued` or `running`, then
render the persisted assistant message when status becomes `completed`. On
refresh, retrieve conversation messages and continue polling any known active
execution.

## Operational notes

- Existing supervisor, specialist, retrieval, citation, approval, and message
  persistence logic remains in `process_chat_message`.
- The worker passes the already-persisted user message ID so it does not create
  a duplicate user message.
- Celery uses late acknowledgements and rejects tasks when a worker is lost.
- A worker must be running; Redis alone does not execute tasks.
- Frontend integration must handle the new `202` response and poll the status
  endpoint. The previous synchronous `ChatTurnResponse` is no longer returned.
