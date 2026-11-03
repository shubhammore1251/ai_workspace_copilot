# Celery execution logging

Celery task lifecycle logging is registered from `app.workers.celery_app`.
Every task emits `TASK_STARTED` and `TASK_FINISHED` with task name, Celery task ID,
entity type/ID, outcome, and elapsed milliseconds. Failures include the exception
traceback; retries emit `TASK_RETRYING`.

Known entity mapping:
- `awc.resolve_support_ticket`: ticket ID
- `awc.process_chat_execution`: persisted chat execution ID
- `awc.ingest_document`: document/file ID
- `awc.execute_automation`: automation execution ID
- `awc.poll_support_mailboxes`: support mailbox polling run

Workflow/agent events emitted through `app.core.execution_logging.log_execution_event`
are correlated with the active Celery task context and written to the same
per-execution JSONL file under `AWC_LOG_DIR` (defaults to `./logs`).

Console output is concise and human-readable. Per-execution JSONL records retain
structured fields. Do not log prompts, customer message bodies, credentials,
connector arguments, or raw document contents.

After deploying, restart all Celery workers (and beat if it imports the app).
