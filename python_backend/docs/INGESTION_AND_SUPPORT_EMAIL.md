# URL ingestion and support mailbox setup

## URL-based knowledge ingestion

`POST /api/v1/files/ingest-url` accepts:

```json
{
  "url": "https://example.com/help/article",
  "scope": "workspace"
}
```

For a PDF, DOCX, XLSX, CSV, or plain-text document URL, the backend downloads the document into private B2 storage. For a webpage URL, it extracts readable page text and stores it as a `.txt` source. Both paths create an ordinary `FileRecord` and enqueue `awc.ingest_document`, which uses the existing extraction, chunking, embedding, Chroma and BM25 indexing pipeline. Conversation scope additionally requires `conversation_id`.

Public URL fetching rejects private/local network destinations, non-default ports, redirects, unsupported content types, and oversized responses. Knowledge Agent no longer scrapes user-provided URLs; it only retrieves indexed workspace content and performs bounded public web search when appropriate.

## Support mailbox setup

1. Save mailbox configuration with `POST /api/v1/connectors/support-mailboxes`:

```json
{
  "support_email": "support@example.com",
  "subject_keywords": ["help", "support", "issue", "ticket"],
  "batch_size": 15
}
```

2. Connect Gmail using `POST /api/v1/connectors/gmail/connect`:

```json
{
  "purpose": "support_inbound",
  "support_mailbox_id": "<saved-mailbox-uuid>"
}
```

3. Polling runs through Celery Beat every `SUPPORT_EMAIL_POLL_INTERVAL_SECONDS` (default 300 seconds), or manually with `python -m scripts.poll_support_emails`.

Each poll fetches at most one batch per connected mailbox, configured between 10 and 20 messages (default 15). Gmail search is restricted to `in:inbox is:unread newer_than:30d`; configured subject keywords are OR-matched. With no keywords, all recent unread inbox messages in that batch are eligible. Actions without a supported query argument are rejected rather than fetching unfiltered mail. Existing external ticket ingestion and duplicate detection are reused.

The poller does not mark messages as read. Duplicate protection is provided by the existing external ticket ingestion identity/deduplication flow. The batch limit is enforced in application code and can be made configurable without a cap later.

## Ticket resolution

`POST /api/v1/tickets/{ticket_id}/resolve` now queues draft generation in Celery. The ticket's `resolution.execution_status` is `queued`, `running`, `completed`, or `failed`. This operation only generates a draft; it does not send customer email or bypass review/approval safeguards.

## Runtime processes

Run a Celery worker:

```bash
celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

Run Celery Beat in a separate process to enable scheduled email polling:

```bash
celery -A app.workers.celery_app:celery_app beat --loglevel=info
```

Set `SUPPORT_EMAIL_POLL_INTERVAL_SECONDS=300` in `python_backend/.env` to adjust the polling interval (minimum 60 seconds).


### Support insights refresh schedule

Set `SUPPORT_INSIGHTS_REFRESH_INTERVAL_SECONDS` in `python_backend/.env` to configure how often Celery Beat checks whether support-insights snapshots need refreshing. The default is `3600` seconds (1 hour); the minimum is `60` seconds. For local testing, use `60` (1 minute) or `180` (3 minutes). Restart Celery Beat after changing the value.