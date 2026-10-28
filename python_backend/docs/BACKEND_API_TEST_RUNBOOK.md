# AI Workspace Copilot — Backend API Test Runbook

**Purpose:** Run a repeatable backend-level acceptance test in Postman before frontend integration. This runbook is a test plan, not evidence that the tests have passed.

## Test run record

- Date:
- Git commit / branch:
- Backend environment: local / staging
- Base URL:
- Tester:
- Test account:
- OpenAI configured: yes / no
- Backblaze B2 configured: yes / no
- Tavily configured: yes / no
- Composio configured: yes / no
- Result: NOT RUN / PASS / PASS WITH ISSUES / FAIL

Use a dedicated development database and test account. Do not run write-action tests against a real mailbox or production files.

## 0. Preconditions

- [ ] Python environment installed: `python -m pip install -e ".[dev]"`
- [ ] Required services reachable: PostgreSQL, Backblaze B2; Chroma local persistence configured.
- [ ] `.env` contains the required local values; do not share it or commit it.
- [ ] Apply migrations: `alembic upgrade head`
- [ ] Start API from `python_backend`: `uvicorn app.main:app --reload`
- [ ] Health check returns `200`: `GET {{baseUrl}}/api/v1/health`
- [ ] OpenAPI page loads: `{{baseUrl}}/docs`
- [ ] Import `postman/AI_Workspace_Copilot_Backend.postman_collection.json` into Postman.
- [ ] Set collection variable `baseUrl` to `http://127.0.0.1:8000` (or your local URL).
- [ ] Ensure `frontend_origins` includes the Origin value used by Postman. Default is `http://localhost:3000`; the collection sends this Origin.
- [ ] Use a password at least 12 characters long.
- [ ] For file tests, prepare small valid sample files: a text-rich PDF, DOCX with a native table, CSV, XLSX, PNG/JPG with readable text/table, and a short supported audio file with clear speech. Upload limit is 20 MiB; media files are subject to a 10 MiB cap and audio duration limit of 300 seconds.
- [ ] Keep the OpenAI, B2, and Composio credentials available only in the local `.env`.

### Baseline local checks (terminal)

Run these before Postman; record output in the run record.

```bash
python -m compileall -q app tools
pytest -q
alembic upgrade head
alembic check
```

A green Postman run does not replace unit tests, and a green unit test suite does not replace live provider checks.

## 1. Authentication and session

Run in order.

### 1.1 Health
`GET /api/v1/health`
- Expected: `200`, JSON `{"status":"ok"}`.
- Result: [ ] PASS [ ] FAIL

### 1.2 Register a fresh test user
`POST /api/v1/auth/register`
```json
{
  "email": "replace-with-a-unique-test-email@example.com",
  "password": "Use-A-Unique-Long-Password-123!"
}
```
- Send `Origin: http://localhost:3000`.
- Expected: `201`, user object; no password or password hash in response.
- If this email already exists, use a different test email. Duplicate registration should return `409`.
- Result: [ ] PASS [ ] FAIL

### 1.3 Login
`POST /api/v1/auth/login`
```json
{
  "email": "{{testEmail}}",
  "password": "{{testPassword}}"
}
```
- Send `Origin: http://localhost:3000`.
- Expected: `200`, response includes `user` and `csrf_token`; session cookie `awc_session` is set by the API and stored by Postman.
- Collection script saves `csrf_token` as `csrfToken`.
- Result: [ ] PASS [ ] FAIL

### 1.4 Authenticated identity
`GET /api/v1/auth/me`
- Expected: `200`, same user ID/email.
- Result: [ ] PASS [ ] FAIL

### 1.5 CSRF token endpoint
`GET /api/v1/auth/csrf`
- Expected: `200` and `csrf_token`. Save it as the collection variable `csrfToken` if login did not already do so.
- Result: [ ] PASS [ ] FAIL

### 1.6 Negative auth / CSRF checks
Run these manually or with the negative-test folder:
- [ ] Request `GET /api/v1/auth/me` with no session cookie -> expected `401`.
- [ ] Send a mutating request without `X-CSRF-Token` -> expected `403`.
- [ ] Send a mutating request with an unapproved/missing `Origin` -> expected `403`.
- [ ] Login with an incorrect password -> expected `401`.
- [ ] Register duplicate email -> expected `409`.
- Result: [ ] PASS [ ] FAIL

## 2. Conversations and chat

### 2.1 Create conversation
`POST /api/v1/conversations`
```json
{"title":"Backend acceptance test"}
```
- Include `X-CSRF-Token: {{csrfToken}}`.
- Expected: `201`, conversation object. Collection saves `conversationId`.
- Result: [ ] PASS [ ] FAIL

### 2.2 List conversations
`GET /api/v1/conversations`
- Expected: `200`, object with `items` and `total`; newly created conversation appears.
- Result: [ ] PASS [ ] FAIL

### 2.3 General chat
`POST /api/v1/conversations/{{conversationId}}/messages`
```json
{"content":"Explain briefly what you can help me with. Do not claim to have performed external actions."}
```
- Include `X-CSRF-Token`.
- Expected: `201`, `user_message`, `assistant_message`, `citations` (may be empty).
- This tests live model access and conversation persistence, but does not prove RAG.
- Result: [ ] PASS [ ] FAIL

### 2.4 Message persistence
`GET /api/v1/conversations/{{conversationId}}/messages`
- Expected: `200`; user and assistant messages from the previous turn appear.
- Result: [ ] PASS [ ] FAIL

## 3. File upload, extraction, chunking, embedding and retrieval

**Important:** upload and ingestion are separate API calls. After each upload, call its `/ingest` endpoint. Use a small valid file and do not upload confidential data.

### 3.1 Upload
`POST /api/v1/files` as `multipart/form-data`, field name `file`.
- In Postman select a local file for the `file` field.
- Supported extensions: `.csv`, `.xlsx`, `.pdf`, `.docx`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.wav`, `.mp3`, `.m4a`, `.ogg`, `.flac`.
- Expected: `201`, file metadata with `ingestion_status: pending`; collection saves `fileId`.
- Expected failures: unsupported extension -> `415`; over-size file -> `413`.
- Result: [ ] PASS [ ] FAIL

### 3.2 Ingest uploaded file
`POST /api/v1/files/{{fileId}}/ingest`
- Include `X-CSRF-Token`.
- Expected: `200`, `file_id`, `ingestion_status`, `chunks_indexed`. For a valid, indexable file, expect a positive chunk count and completed status.
- If this fails, inspect backend logs and file metadata before continuing.
- Result: [ ] PASS [ ] FAIL

### 3.3 Verify file metadata and extraction
- `GET /api/v1/files/{{fileId}}`: expect `200`, same file and final ingestion status.
- `GET /api/v1/files/{{fileId}}/extraction`: for image/audio expect status/provider/model and extracted text (or an actionable error); for other types `not_started` may be normal.
- `GET /api/v1/files`: expect the uploaded file in the authenticated user's list.
- Result: [ ] PASS [ ] FAIL

### 3.4 RAG answer with citations
In the existing conversation, ask a question whose answer is uniquely present in the uploaded file, for example:
`POST /api/v1/conversations/{{conversationId}}/messages`
```json
{"content":"According to my uploaded test document, what is the exact TEST FACT and which source supports it? If it is not present, say you could not find it."}
```
Replace `TEST FACT` with a unique phrase/value in your sample file.
- Expected: `201`; assistant response should be grounded in the file, and `citations` should reference the uploaded source when retrieval finds it.
- Also ask for a fact not in the file; the assistant should not invent a citation or claim the file says it.
- Result: [ ] PASS [ ] FAIL

### 3.5 Repeat for each file type
Repeat 3.1–3.4 with a separate upload and record the file ID for each:
- [ ] PDF text extraction → chunks indexed → RAG citation.
- [ ] DOCX text/native table extraction → chunks indexed → RAG citation.
- [ ] CSV → chunks indexed; ask a question about a unique row.
- [ ] XLSX → chunks indexed; ask a question about a unique cell/row.
- [ ] PNG/JPG/WebP → vision extraction text → extraction endpoint → chunks indexed → RAG answer.
- [ ] Short WAV/MP3/M4A/OGG/FLAC → transcription → extraction endpoint → chunks indexed → RAG answer.
- [ ] Corrupt or unsupported file content produces a clear failure without a false completed status.
- [ ] Delete a test file with `DELETE /api/v1/files/{{fileId}}`; expect successful deletion and verify it no longer appears in list/retrieval.

## 4. Support ticket workflow

- [ ] Create a ticket and verify persisted triage fields.
- [ ] Upload and ingest a document containing known support guidance.
- [ ] Generate a resolution draft and verify relevant evidence/source metadata is included when retrieval finds it.
- [ ] Verify a no-evidence case is clearly identified and does not invent product-specific claims.
- [ ] Exercise approve, edit, reject, escalate, and resolve decisions. Approval must not send email.
- [ ] Submit the same external webhook event twice and verify the second request is reported as a duplicate rather than creating another ticket.
- [ ] Verify ticket list filters and `GET /api/v1/dashboard/summary` return only the authenticated user's data.
- Result: [ ] PASS [ ] FAIL

## 5. Task API and agent workflow

### 5.1 Create task
`POST /api/v1/tasks`
```json
{
  "title": "Knowledge workflow acceptance test",
  "input_text": "Find the exact TEST FACT in my uploaded test document and cite the source. If the document is not available, report that clearly."
}
```
- Include `X-CSRF-Token`.
- Expected: `201`, status `queued`; collection saves `taskId`.
- Result: [ ] PASS [ ] FAIL

### 5.2 Run task
`POST /api/v1/tasks/{{taskId}}/run`
- Include `X-CSRF-Token`.
- Expected: task transitions through running and finishes `completed` or reports a structured `failed` result. A `200` alone is not a pass if the result is incorrect.
- Result: [ ] PASS [ ] FAIL

### 5.3 Inspect result and events
- `GET /api/v1/tasks/{{taskId}}`: inspect status, result, errors and timestamps.
- `GET /api/v1/tasks/{{taskId}}/events`: expect created/started and terminal events.
- `GET /api/v1/tasks`: task appears in the current user's list.
- Result: [ ] PASS [ ] FAIL

### 5.4 Tools/action approval safety
Use only a dedicated test account and non-destructive test data.
- [ ] Request a supported write action; verify it creates a `waiting_for_approval` task and does not execute the external action before approval.
- [ ] Reject it via `POST /api/v1/tasks/{{taskId}}/reject`; expect `cancelled`; verify provider state did not change.
- [ ] For a safe, reversible test write only, create a fresh request, inspect its persisted action plan, approve with `POST /api/v1/tasks/{{taskId}}/approve`, then independently verify the provider result.
- [ ] Verify approval cannot execute a different or modified action than the one the user reviewed.
- [ ] Verify unsupported action/tool names fail closed.
- **Do not mark this section PASS without independently checking the connected provider.**
- Result: [ ] PASS [ ] FAIL

## 6. Composio OAuth and tool availability

### 6.1 List providers
`GET /api/v1/connectors`
- Expected: all twelve providers appear with a `configured` flag: `gmail`, `googlesheets`, `googledrive`, `trello`, `microsoft_teams`, `jira`, `googlecalendar`, `slack`, `outlook`, `notion`, `hubspot`, and `zendesk`.
- If `configured: false`, check the corresponding Auth Config ID in `python_backend/.env`.
- Result: [ ] PASS [ ] FAIL

### 6.2 Start OAuth
`POST /api/v1/connectors/{{provider}}/connect`
- Allowed provider values: `gmail`, `googlesheets`, `googledrive`, `trello`, `microsoft_teams`, `jira`, `googlecalendar`, `slack`, `outlook`, `notion`, `hubspot`, and `zendesk`.
- Include `X-CSRF-Token`.
- Expected: `200`, `connection_id`, `redirect_url`, status `pending`.
- Open `redirect_url` in a browser and complete OAuth.
- Result: [ ] PASS [ ] FAIL

### 6.3 Verify connection
- `GET /api/v1/connectors/connections`: expected connection appears only for current user.
- `GET /api/v1/connectors/connections/{{connectionId}}/status`: poll after OAuth; expect `connected`.
- Check status again if OAuth is still pending.
- Result: [ ] PASS [ ] FAIL

### 6.4 Agent can use connected toolkit
- Ask for a **read-only** action against test data (e.g. list recent test emails or list a test Drive folder).
- Confirm the agent used the correct connected account and returns a provider-backed result.
- Confirm another user cannot see or use this connection.
- Result: [ ] PASS [ ] FAIL

## 7. Ownership and security smoke tests

Use two separate test users and files/conversations/tasks/connections created by each. Do not use production data.

- [ ] User A cannot read User B's file metadata, download, extraction, conversation, task, task events or connector connection by substituting the ID. Expect `404` or another intentional non-disclosing denial.
- [ ] User A cannot delete or ingest User B's file.
- [ ] User A cannot approve/reject/run User B's task.
- [ ] Requests with no session are denied for protected endpoints (`401`).
- [ ] Mutating endpoints reject missing/invalid CSRF (`403`).
- [ ] Mutating endpoints reject missing/disallowed Origin (`403`).
- [ ] Filenames with path traversal are sanitized; uploaded bytes cannot select the B2 object key.
- [ ] Unsupported extension / malformed content / oversized file is rejected.
- [ ] Web scraper rejects localhost/private/reserved IP destinations, disallowed schemes and unsafe redirect behavior.
- [ ] External write is not executed before approval.
- [ ] Secrets, session tokens and provider credentials are not present in API responses/logs.
- Result: [ ] PASS [ ] FAIL

This is a smoke checklist, not a penetration test. Add automated security tests and a separate frontend/browser review later.

## 8. Timeout, failure and reliability checks

- [ ] OpenAI unavailable/invalid key: request fails clearly and does not persist a false successful answer.
- [ ] B2 unavailable: upload returns a controlled error and does not leave a misleading database record.
- [ ] Vision/transcription failure: file extraction status records failure and exposes a bounded, useful error.
- [ ] Embedding/Chroma/BM25 failure: ingestion is not marked completed if indexing did not complete.
- [ ] Composio timeout/provider failure: connection/action status is clear; no duplicate write on retry.
- [ ] Long-running task: response time is measured and task state/events are inspectable.
- [ ] Rate limit: repeated login/register attempts eventually return rate-limit response (test cautiously).
- [ ] Database restart / API restart: persisted records remain; in-memory state is not required for task/file ownership.
- Record actual response times and backend logs. Define acceptable latency thresholds before marking a performance test PASS.

## 9. Final acceptance gate

Mark backend API readiness only when:
- [ ] Unit tests pass in the configured environment.
- [ ] All core Postman flows above pass or documented blockers are explicitly accepted.
- [ ] At least one real sample of each required file type passes extraction → indexing → retrieval.
- [ ] Task status and event persistence are correct.
- [ ] Composio OAuth/read actions work with a test account.
- [ ] Approval and rejection are verified against provider state.
- [ ] Cross-user ownership and CSRF/Origin negative tests pass.
- [ ] Known limitations are recorded in `docs/IMPLEMENTATION_STATUS.md`.

**Do not mark the entire backend “complete” solely because the happy path works.** Mark each capability separately: Auth, Chat, RAG, PDF/DOCX, CSV/XLSX, image, audio, tasks, Composio OAuth, Composio reads, approval-gated writes, ownership/CSRF, and failure handling.
