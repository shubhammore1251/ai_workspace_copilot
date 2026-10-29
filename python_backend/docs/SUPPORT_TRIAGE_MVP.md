# Support Triage & Resolution — Current MVP

## Workflow

1. An authenticated user submits a ticket to `POST /api/v1/tickets`, or an external integration submits it through the client-ID/client-secret webhook.
2. The ticket is stored in PostgreSQL and triaged with deterministic rules for category, priority, urgency signals, missing information, and routing recommendation.
3. Recent open tickets are checked for likely duplicates. Customer history is continuity context only; repeat contact must not reduce priority.
4. `POST /api/v1/tickets/{ticket_id}/resolve` enters through the main Supervisor graph and routes to the dedicated Support Resolution graph.
5. The workflow retrieves eligible, active, completed workspace document chunks across the user's conversations. Per-conversation candidates are combined and reranked with the shared lightweight reranker. The ticket subject/body are the retrieval query; the ticket itself is not automatically added to the knowledge index.
6. The resolution step creates a draft grounded in the available evidence or uses a safe fallback. The response records evidence/source metadata, execution trace, review status, and `external_action_executed=false`.
7. A human records `approve`, `edit`, `reject`, `escalate`, or `resolve` through the review endpoint. Approval is for manual sending only and does not send a message.

## Endpoints

- `POST /api/v1/tickets` — create and triage a ticket.
- `GET /api/v1/tickets` — list tickets with `status`, `priority`, `category`, `source`, and `search` filters, plus pagination.
- `GET /api/v1/tickets/{ticket_id}` — retrieve a ticket owned by the current user.
- `POST /api/v1/tickets/{ticket_id}/resolve` — generate and persist a human-reviewable draft.
- `POST /api/v1/tickets/{ticket_id}/review?decision=...` — record a review decision. `edit` also requires `draft_response`.
- `POST /api/v1/integrations/webhooks/tickets` — ingest an external ticket with client ID and client secret headers.
- `GET /api/v1/dashboard/summary` — return user-scoped counts, seven-day incoming volume, category counts, and recent activity.

## Graph

`Supervisor → Triage → Customer Context / Duplicate Check → Knowledge Retrieval → Prepare Context / Policy Decision → Optional Tools → Draft or Safe Fallback → Human Review Gate`

The tools step runs only when an operator explicitly supplies `tool_query`; ticket text alone never triggers connected-tool calls.

## Safety boundaries

- No customer message is automatically sent by this graph.
- A possible duplicate is not automatically merged.
- Customer history does not lower priority.
- Ticket, customer, triage, and draft records remain operational PostgreSQL data by default; they are not automatically indexed for RAG.
- Retrieval uses user-owned active, completed documents and source metadata.
- External write actions are disabled until a dedicated approval mechanism is implemented.

## Evaluation

Measure ticket classification against labeled examples and compare vector-only, BM25-only, hybrid RRF, and hybrid-plus-reranking retrieval against labeled relevant passages. Track Recall@k, MRR/nDCG, latency, token/model-call counts, and human handling time against a measured manual baseline. No performance improvement is claimed until these tests are run.
