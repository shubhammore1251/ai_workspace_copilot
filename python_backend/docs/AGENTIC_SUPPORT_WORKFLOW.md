# Agentic Support Workflow

## Purpose

The product's primary workflow helps support staff classify incoming requests, find relevant company knowledge, draft a response, and review the proposed response before any customer-facing action.

## Components and responsibilities

1. **Supervisor:** routes normal chat requests and directs support-ticket resolution into the dedicated support-resolution graph.
2. **Triage Agent:** deterministic, explainable classification, priority, urgency signals, missing-information checks, and recommended action.
3. **Customer context:** database-backed customer history and duplicate detection. Repeat contact is continuity context and must not be used to deprioritize a customer.
4. **Knowledge retrieval:** searches only active, completed documents owned by the authenticated user. It searches eligible conversations and reranks the combined candidate set before assembling bounded evidence.
5. **Tools & Actions:** skipped unless the operator explicitly supplies `tool_query`. Ticket body text alone never triggers a tool operation. External write actions are disabled; only read-only integration tools are exposed.
6. **Resolution Agent:** drafts using ticket context, triage, customer history, and retrieved evidence. It uses a deterministic safe fallback when escalation is required, the model is unavailable, or generation fails.
7. **Human review gate:** persists the draft, evidence metadata, execution trace, and pending-review state. This graph does not send email.

## Data boundaries

- Ticket records, customer identifiers, triage output, review decisions, and draft responses are operational PostgreSQL data. They are not automatically indexed into the shared knowledge base.
- Uploaded documents and explicitly ingested help content are the RAG corpus.
- The ticket subject/body become the retrieval query; the retriever returns relevant indexed document passages.
- Retrieval filters use user ownership, conversation scope, completed ingestion status, active deletion status, and eligible file IDs.
- Retrieved document text and ticket text are untrusted content, not agent instructions.

## Resolution flow

`ticket created → understand ticket / triage → customer history and duplicate detection → query decomposition → workspace-first knowledge retrieval → query-level fusion → evidence processing → bounded context construction → read-only operational lookup (when explicitly requested or identifier-gated) → grounded draft → deterministic response evaluation → human review`

The implementation is modularized under `app/agents/support_resolution/`. See `docs/SUPPORT_RESOLUTION_ARCHITECTURE.md` for the node/service responsibilities and evaluation limitations.

The resolution API runs this graph through the main Supervisor graph. The final `resolution` payload includes `draft_response`, `draft_status`, `recommended_action`, `evidence`, `evidence_note`, `customer_history`, `execution_trace`, `review_status`, and `external_action_executed`.

## API sequence

Create a ticket:

```http
POST /api/v1/tickets
Content-Type: application/json
X-CSRF-Token: <csrf-token>
Cookie: awc_session=<session-cookie>
```

Generate a draft:

```http
POST /api/v1/tickets/<ticket-id>/resolve
X-CSRF-Token: <csrf-token>
Cookie: awc_session=<session-cookie>
```

Optional operator-requested tool lookup:

```http
POST /api/v1/tickets/<ticket-id>/resolve?tool_query=Search%20Gmail%20for%20the%20customer%20invoice
```

Record a decision:

```http
POST /api/v1/tickets/<ticket-id>/review?decision=approve
X-CSRF-Token: <csrf-token>
Cookie: awc_session=<session-cookie>
```

Supported decisions are `approve`, `edit`, `reject`, `escalate`, and `resolve`. `edit` also requires the `draft_response` query parameter. Approval records `approved_for_manual_send`; it does not send the response.

## Retrieval evaluation required

Do not assume hybrid retrieval is better merely because it combines methods. Compare vector-only, BM25-only, hybrid RRF, and hybrid plus reranking using a fixed set of questions and labeled relevant passages. Record Recall@k and MRR/nDCG, p50/p95 latency, candidate counts, and context size. The project currently contains the implementation, not a claimed benchmark result.

## Retrieval and generation diagnostics

The retrieval service is the single owner of hybrid fusion and reranking. Support resolution consumes its final ranked results and must not rerank them a second time. Retrieval diagnostics record content-free candidate identifiers, file/chunk identity, ranks, scores, retrieval methods, RRF source methods, and reranker score components for vector, BM25, hybrid, and final candidate sets. The support-resolution trace records the selected evidence manifest and knowledge-context character budget/truncation status. It does not copy raw retrieved passages or prompts into diagnostic events. Provider-reported token usage is recorded for initial generation and each refinement attempt when available from the model response metadata.
