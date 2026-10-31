# AI Workspace Copilot

AI Workspace Copilot is a support-focused agentic workspace. It combines company knowledge, incoming support-ticket ingestion, AI triage, evidence retrieval, response drafting, background execution, and human-controlled customer-facing decisions.

This repository handoff documents the current backend implementation and the intended frontend experience. Read this file first, then the component-specific guides:

- [Backend README](python_backend/README.md)
- [Frontend README](next_frontend/README.md)

> **Implementation boundary:** documentation distinguishes implemented behavior from planned behavior. In particular, Gmail polling is scheduled through Celery Beat, but Gmail messages are not yet marked read by the current worker, and automatic resolution dispatch immediately after ticket creation is not yet wired.

## 1. Product goals

The application is intended to help a support team:

1. Receive tickets from webhooks and a configured support inbox.
2. Triage requests and identify likely duplicates.
3. Retrieve relevant company documentation and customer history.
4. Generate evidence-grounded suggested replies.
5. Keep customer-facing actions behind a human approval boundary.
6. Track each workflow run, its stages, failures, and final outcome in the Automations UI.
7. Use a conversational AI workspace with company knowledge and connected tools.

The application is not intended to silently send customer-facing messages or perform unrestricted external write actions.

## 2. Repository layout

The application is organized into separate frontend and backend projects:

```text
AI-Workspace-Copilot/
├── README.md                 # Application architecture and operating guide
├── python_backend/
│   ├── README.md             # FastAPI, agents, integrations, workers and tests
│   ├── app/
│   ├── alembic/
│   ├── docs/
│   ├── scripts/
│   ├── tests/
│   ├── tools/
│   ├── Dockerfile
│   └── pyproject.toml
└── next_frontend/
    └── README.md             # Frontend pages, UX behavior and integration contract
```

The ZIP accompanying this README contains the backend project and the three README files. It does not contain the Next.js source tree; `next_frontend/README.md` is documentation to place alongside the existing frontend project.

## 3. Technology architecture

| Layer | Technology / responsibility |
|---|---|
| Web application | Next.js App Router, React, TypeScript |
| UI | Tailwind CSS, shadcn/ui and reusable components |
| API | Python 3.11+, FastAPI, Pydantic |
| Persistence | PostgreSQL, SQLAlchemy 2.x |
| Schema history | Alembic plus reviewed development schema synchronizer |
| Authentication | Database-backed sessions, HttpOnly cookies and CSRF protection; no JWT |
| AI orchestration | LangGraph / LangChain |
| Models | OpenAI chat and embedding models when configured |
| Knowledge retrieval | Chroma dense retrieval, SQLite FTS5/BM25 lexical retrieval, fusion and reranking |
| Original file storage | Backblaze B2 when configured |
| Background execution | Celery workers |
| Scheduling and broker | Redis; Celery Beat schedules recurring work |
| External integrations | Composio-connected services; Tavily for optional web search |

### High-level architecture

```text
                       Next.js frontend
        Overview | Inbox | Knowledge | Chat | Automations
                     Connections | Settings
                              |
                              | HTTP + session cookie + CSRF
                              v
                         FastAPI API
                              |
          +-------------------+--------------------+
          |                   |                    |
          v                   v                    v
      PostgreSQL         B2 object storage     Composio / APIs
          |                (when enabled)       Gmail, Drive,
          |                                      other tools
          |
          +-------------------------+
                                    |
                                    v
                              Redis broker
                                    ^
                                    |
                   +----------------+----------------+
                   |                                 |
              Celery Beat                       Celery Worker
             recurring schedule             background execution
                   |                                 |
                   +------ poll support inbox -------+
                                                     |
                              +----------------------+
                              |
                  LangGraph supervisor / specialists
                              |
                Triage | Knowledge | Support Resolution
                              |
                    Persisted ticket / execution data
```

PostgreSQL is the source of truth for application records. Redis is used for queueing, scheduling coordination and shared rate-limit storage; it is not the primary application database.

## 4. Main application areas

The UI screenshots supplied with this handoff represent the current visual direction. They show the following areas:

- **Overview:** workspace-level dashboard and ticket metrics.
- **Inbox:** ticket list, search, filters, status, priority, category, source and received time.
- **Ticket detail:** customer message, triage summary, suggested response, review actions, ticket details, customer history and retrieved knowledge.
- **Knowledge Base:** document and URL sources, ingestion status, upload/retry controls and retrieval readiness.
- **Chat Assistant:** conversational access to company knowledge, conversation history, conversation-specific files and retrieved passages.
- **Automations:** workflow stage definitions and recent workflow runs with per-stage status, timestamps and failure states.
- **Connections:** inbound ticket sources (webhook and support inbox) separately from AI tool connections (for example Gmail, Drive and Sheets).
- **Settings:** workspace/application settings.

The screenshots are visual references, not proof that every displayed control is already connected to a live backend endpoint. The frontend README records prototype/demo boundaries visible in the supplied screens.

## 5. Ticket sources and support inbox setup

There are two distinct ticket-ingestion paths:

### A. Webhook

An external helpdesk or customer-facing application can submit a ticket using the configured integration credentials. Webhook events are authenticated and idempotently recorded. Webhook ingestion does not use support-mailbox subject keywords or Gmail classification rules.

### B. Support inbox

The support inbox is configured separately from ordinary AI tool connections:

1. Create a support-mailbox configuration with `support_email`, optional `subject_keywords`, and `batch_size`.
2. Connect a Gmail account through Composio using the `support_inbound` purpose and that mailbox's ID.
3. The connection is associated with the support-mailbox configuration.
4. Celery Beat periodically enqueues the support-mailbox polling task.
5. A Celery worker fetches a bounded page of unread inbox messages from the connected Gmail account.
6. The email classifier determines whether each message is a genuine support request.
7. Eligible messages are passed to the shared external-ticket ingestion service, which performs duplicate detection, triage and persistence.
8. Integration events provide idempotency and preserve skipped/created outcomes.

The configured support email address is application configuration; it is not itself the OAuth identity. Composio authorizes the actual Gmail account.

Ordinary Gmail tool access and support-inbox polling are separate connection purposes. Do not conflate a general Gmail tool connection with a `support_inbound` mailbox connection.

## 6. Current support-resolution policy

The agreed initial policy is:

- Automatically ingest eligible tickets.
- Automatically prepare an AI-generated resolution draft using triage, customer history and retrieved company knowledge.
- Do not send customer-facing messages automatically.
- Require a human to approve, edit, reject or escalate the proposed response.
- Approval records authorization for a separate manual send; it does not send an email.
- Automatic review bypass is **not enabled** in the current policy. It may be considered later only with explicit, tested low-risk criteria and safeguards.

### Target end-to-end ticket lifecycle

```text
Ticket received
      |
      v
Triage and duplicate detection
      |
      v
Customer history / context
      |
      v
Knowledge retrieval
      |
      v
Resolution draft generation
      |
      v
Human review required?
      |
      +---- Yes ----> Awaiting reviewer decision
      |                    |
      |                    +--> Approve / Edit / Reject / Escalate
      |                    |
      |                    v
      |               Record outcome
      |
      +---- No -----> (Future policy only; not enabled)
```

**Current implementation boundary:** the support-resolution workflow and review API exist. The resolution API queues the background draft-generation task. The email polling worker does not yet automatically enqueue resolution after creating a ticket. That dispatch is a planned integration step, not an existing behavior.

## 7. Automations screen: intended data contract

The supplied Automations UI shows these six stages:

1. Ticket received
2. Triage
3. Knowledge retrieval
4. Draft generation
5. Human review
6. Outcome recorded

The screen should eventually display persisted workflow-run data, not hard-coded demo runs. Each run should have a stable run identifier, ticket reference, start/end timestamps, overall status, and stage-level status/details/timestamps.

Expected stage states include:

- `pending`
- `running`
- `completed`
- `awaiting_review`
- `skipped`
- `failed`

Final run states should distinguish completion, awaiting review and failure. A rejected or escalated review decision is a recorded business outcome, not necessarily a technical workflow failure.

The current backend stores support-resolution execution traces and ticket resolution metadata in the ticket's `resolution` JSON. It does **not** yet provide a complete dedicated persistent workflow-run/stage API matching the Automations screen. Existing `AgentExecution` records are for background chat executions, not ticket automation runs. A dedicated workflow-run persistence/API layer is a future implementation item.

The Create rule control is not backed by a rule-management feature in the current backend. Keep it hidden or disabled with an explicit unavailable state until rule creation is implemented.

## 8. Background processes

The backend has a Celery application with a periodic support-mailbox schedule. The schedule interval is configured by `SUPPORT_EMAIL_POLL_INTERVAL_SECONDS` and defaults to 300 seconds (5 minutes); the Celery configuration enforces a minimum of 60 seconds.

Run the API, worker and scheduler as separate long-running processes:

```bash
# API
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Celery worker
celery -A app.workers.celery_app.celery_app worker --loglevel=info

# Celery Beat scheduler (one active instance for this schedule)
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

PostgreSQL and Redis must also be running. Beat only publishes scheduled tasks; the worker executes them. Running Beat without a worker does not process email.

See [Backend README — Background jobs](python_backend/README.md#background-jobs).

## 9. Data boundaries and security

- Ticket content is operational data. Tickets are not automatically inserted into the company knowledge index.
- Company knowledge and conversation-specific files have distinct retrieval scopes.
- Retrieval must be scoped to the authenticated owner and eligible, active, completed sources.
- Original uploaded files are stored in configured object storage; metadata and ownership are in PostgreSQL.
- Session authentication uses HttpOnly cookies, CSRF protection and database-backed revocation. Do not introduce JWT without an explicit architecture decision.
- Connected tools are accessed through the backend's allowlisted integration path.
- External write actions remain disabled in the current agent-tools policy.
- Human approval is required before customer-facing actions. Approval is not equivalent to sending.
- Never commit `.env`, API keys, OAuth secrets, webhook secrets or customer data.

## 10. Current implementation vs. next work

| Area | Current state |
|---|---|
| Session authentication and CSRF | Implemented |
| Conversations and background chat execution | Implemented with Celery and persisted `AgentExecution` |
| File upload and document ingestion | Implemented; provider/storage configuration required |
| Hybrid knowledge retrieval | Implemented |
| Supervisor and specialist-agent routing | Implemented |
| Ticket API and webhook ingestion | Implemented |
| Ticket triage and duplicate detection | Implemented |
| Support-mailbox configuration and Composio Gmail connection | Implemented |
| Gmail unread polling through Celery Beat | Scheduled task is configured |
| Email classification and ticket persistence | Implemented |
| Gmail mark-as-read after successful processing | **Not implemented yet** |
| Automatic resolution dispatch after email ticket creation | **Not implemented yet** |
| Resolution draft generation and human review API | Implemented; resolution currently needs an explicit API trigger |
| Automatic review bypass | Not enabled; requires a future explicit safety policy |
| Dedicated ticket automation run/stage persistence and API | **Not implemented yet** |
| Automations UI backed by real run data | Not yet verified/connected; supplied UI includes demo data |
| Create automation rule feature | Not implemented |
| Frontend live API integration | Must be verified against the current Next.js source |

### Recommended implementation order

1. Implement safe Gmail mark-as-read behavior after durable processing. Keep messages unread on classification or persistence errors; confirm duplicate events before marking those messages read.
2. Run and verify API + worker + Beat together; test multiple polling cycles, retry behavior, pagination and idempotency.
3. Automatically enqueue support resolution after a newly created eligible ticket has committed. Use an idempotent dispatch mechanism.
4. Add a dedicated persistent ticket workflow-run/stage model and APIs, or explicitly extend existing persisted structures after reviewing trade-offs.
5. Update the Automations UI to render real run/stage data, including awaiting-review and failure states.
6. Complete end-to-end review tests and then integrate/verify the remaining frontend pages against live APIs.

## 11. Documentation maintenance

When implementation changes:

- Update `python_backend/README.md` for backend behavior, APIs, workers, data models and tests.
- Update `next_frontend/README.md` for page behavior, UI state, API integration and prototype-to-live transitions.
- Update this root README when system architecture, end-to-end workflows, policy or cross-component contracts change.

Record planned work as planned. Move it to implemented only after the code and relevant tests confirm it.
