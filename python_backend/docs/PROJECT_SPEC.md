# AI Workspace Copilot — Current Product Specification

## Product goal

AI Workspace Copilot helps support teams process customer tickets by combining explainable triage, customer context, retrieval over company knowledge, response drafting, and human review. Workspace chat is a supporting interface to the same knowledge capability.

## Current architecture

- FastAPI, Pydantic, SQLAlchemy 2.x and PostgreSQL provide API and system-of-record responsibilities.
- Authentication uses Argon2id and opaque server-side sessions, with CSRF and Origin checks; no JWT.
- Original uploaded files use configured Backblaze B2 storage. PostgreSQL stores metadata, extractions, conversations, tasks, integration events, and tickets.
- Chroma stores dense vectors; the BM25 service provides lexical retrieval. The shared pipeline performs vector search, BM25, reciprocal-rank fusion, lightweight reranking, and bounded context assembly.
- LangGraph provides a Supervisor graph and dedicated support-resolution graph.

## Agent/workflow responsibilities

- **Supervisor:** routes chat/task requests and ticket resolution.
- **Knowledge Agent:** searches workspace knowledge and can use configured web search or public-URL reading.
- **Triage Agent:** deterministic classification, priority, signals, missing information and recommended action.
- **Support Resolution:** customer context, duplicate detection, knowledge retrieval, optional explicitly requested tools, response drafting and human-review gate.
- **Tools & Actions:** user-scoped connected tools; external writes require explicit persisted approval.

The Data Analyst and GitHub/repository agent workflows are retired and are not current features.

## Knowledge and ticket data

Uploaded documents and approved ingested sources are chunked, embedded and indexed. Ticket records, customer details, triage values and draft responses remain operational database data by default. Ticket subject/body text is used as a retrieval query; historical-ticket vector search is not currently part of the default design.

## Support workflow

1. Ingest ticket from the authenticated API or client-ID/client-secret webhook.
2. Persist an idempotent external event when applicable and create the ticket in PostgreSQL.
3. Triage and collect customer history / duplicate context.
4. Route via Supervisor to support resolution.
5. Retrieve active, completed workspace documents owned by the user, across eligible conversations, and rerank combined candidates.
6. Draft a response grounded in available evidence or use a safe fallback.
7. Record human review. Approval permits manual sending only; the endpoint does not send email.

## Current dashboard contract

`GET /api/v1/dashboard/summary` returns ticket counts, seven-day incoming volume, category counts, recent activity, and metric notes. Average response time and auto-resolution rates are intentionally omitted until the schema stores reliable timestamps/outcomes.

## Non-goals

- A dedicated Data Analyst agent.
- A GitHub repository-intelligence agent.
- Automatically sending customer responses after draft approval.
- Claiming retrieval or business performance improvements without measured baselines.
