# Future Improvements

This document records engineering opportunities identified during review. Items in this file are proposals unless explicitly marked otherwise. They are not part of the current shipped behavior.

## Status vocabulary

- **Implemented:** Present in the inspected source.
- **Proposed:** Designed at a high level but not implemented.
- **Needs measurement:** Requires a benchmark or production-like evaluation before its value can be claimed.

## 1. Context-aware LLM response caching

<small>Status: Proposed — not implemented</small>

### Problem

Repeated support questions can trigger repeated retrieval and generation even when the relevant company policy or knowledge has not changed. Examples include questions about a workspace's refund policy, warranty rules, or standard troubleshooting steps.

However, not every repeated-looking question is safe to cache. Ticket summaries and recommendations depend on the current ticket state. Questions about customer-specific operational facts require fresh, authorized data. A cache must not return one customer's answer to another customer.

### Proposed processing model

Classify a request before deciding whether an existing result is reusable. The first version should use deterministic rules and existing request metadata where possible. Do not add another LLM call solely to decide whether an LLM call can be skipped.

| Request category | Example | Proposed handling |
|---|---|---|
| Reusable workspace knowledge | "What is our refund policy?" | Retrieve from the authenticated workspace's knowledge scope; consider reusing a cached answer only when the question and knowledge version are compatible |
| Ticket-specific analysis | "Summarize this ticket" | Cache separately by ticket identity and ticket/context version; invalidate when relevant ticket data changes |
| Ticket reasoning | "What should we do next for this issue?" | Treat as ticket-specific; require current ticket facts and evidence before reuse |
| Conversation-dependent follow-up | "Can you explain the second option?" | Use current conversation context; do not reuse a standalone answer without matching conversation state |
| Live operational data | "Has this refund been processed?" | Perform a fresh authorized read against the relevant connected system; do not reuse a stale customer-specific result |
| Action request | "Issue the refund" | Follow tool authorization, validation, and human-approval rules; never satisfy by returning a cached answer |

### Cache layers to consider

1. **Retrieval-result cache:** Cache eligible candidate IDs/results for a workspace and normalized query, keyed by knowledge/index version. This can avoid repeating vector/BM25 retrieval, but must still preserve owner and file-scope checks.
2. **Workspace knowledge-answer cache:** Cache generated answers only when the request is classified as reusable knowledge and the source set/version and workspace scope match.
3. **Ticket-analysis cache:** Cache a summary or analysis against a ticket version and relevant context fingerprint. A new customer message, ticket edit, changed operational result, or changed knowledge dependency should invalidate the result.
4. **Conversation context reuse:** Reuse validated context or evidence where safe, but allow a fresh model response when the wording, intent, or conversational state calls for it.

### TTL and invalidation

Every entry should have a finite TTL. Initial values must be selected through measurement, not treated as permanent design constants.

Possible starting ranges for an experiment:

| Entry | Initial TTL to evaluate | Additional invalidation |
|---|---:|---|
| Workspace knowledge retrieval/answer | 15–30 minutes | Knowledge file ingestion, replacement, deletion, or index generation change |
| Ticket summary/analysis | 5–15 minutes | Ticket update, new ticket message, changed attachment, changed relevant evidence |
| Conversation-derived context | 1–5 minutes | New message, conversation clear/delete, or context revision |
| Live operational results | Prefer no shared answer cache initially | If later cached, use provider-specific freshness and identity rules |

The existing ticket-list and ticket-summary database-read cache is separate: it currently uses a 30-second TTL and post-commit invalidation.

### Cache-key and isolation requirements

A cache key must include enough information to prevent cross-scope reuse. Depending on the layer, this may include:

- Workspace/user identity and authorization scope.
- Normalized intent and query fingerprint.
- Ticket ID and ticket/context version.
- Conversation ID and relevant history version.
- Eligible file IDs or a stable knowledge-index generation/version.
- Model, prompt/template version, and response format where generated text is cached.
- Tool/provider identity and freshness metadata for any operational result.

Do not use semantic similarity as the only cache validation. Two questions can be linguistically similar but refer to different customers, tickets, policies, or actions. Semantic matches should be revalidated against intent, scope, source version, and data freshness before reuse.

### Suggested implementation sequence

1. Add request classification for the categories above using deterministic signals and existing ticket-chat intent classification where appropriate.
2. Add metrics-only instrumentation first: classification, candidate cacheability, retrieval time, model time, token usage, and expected cache namespace. Do not serve cached answers yet.
3. Implement exact-match caching for one low-risk workspace-knowledge use case with a short TTL and knowledge-version invalidation.
4. Add ticket-scoped summary caching with ticket-version invalidation.
5. Evaluate semantic matching only after exact-match behavior is correct and a representative evaluation set exists.
6. Add hit/miss, stale rejection, invalidation, and avoided-token metrics to the LLM usage/operations view.

### Safety constraints

- Never share ticket-specific content across tickets or workspaces.
- Never cache an authorization decision as a substitute for checking current permissions.
- Never reuse a write action, approval, or provider result as if it were newly executed.
- Do not return stale order, payment, refund, shipment, or account status.
- Cache failures should fail open to the normal retrieval/model path.
- Treat cache invalidation as part of correctness, not merely a performance enhancement.

### Expected value and how to validate it

The intended benefit is reduced repeated retrieval and generation for genuinely reusable questions. The project should not claim a token or cost reduction until measured.

Track:
- Exact and semantic cache hit rates.
- Rejected cache candidates and stale-entry rejections.
- Retrieval calls avoided.
- LLM calls and tokens avoided.
- End-to-end latency for hit and miss paths.
- Incorrect reuse incidents, which should remain zero in the evaluation set.

## 2. Retrieval evaluation dataset

<small>Status: Proposed — needs measurement</small>

Create a curated set of realistic support questions paired with expected source documents and relevant passages. Include exact terminology, paraphrases, error codes, policy questions, ambiguous questions, and questions with no answer in the knowledge base.

Evaluate vector-only, BM25-only, hybrid RRF, and reranked results using recall@k, precision@k, MRR or nDCG where suitable. Keep this evaluation separate from anecdotal examples.

## 3. Workflow and cost profiling

<small>Status: Partially supported by existing telemetry; benchmark process proposed</small>

Use existing execution traces and LLM usage records to establish a repeatable baseline for:

- Per-node latency.
- Model and embedding calls per ticket.
- Input/output tokens by workflow and operation.
- Retrieval candidate counts and evidence counts.
- Response fallback and evaluation-failure rates.

Compare changes against the same dataset and configuration. Avoid publishing percentage improvements without recorded measurements.

## 4. Retrieval and response quality evaluation

<small>Status: Proposed</small>

Expand deterministic checks with a human-reviewed evaluation set. Review evidence relevance, citation correctness, factual support, completeness, and safe handling of missing evidence. Deterministic response checks are useful guardrails, but they are not a substitute for semantic factuality evaluation.

## 5. Documentation and diagram alignment

<small>Status: Ongoing documentation task</small>

Keep the Agent Studio visualization explicitly labeled as an illustrative architecture view. If live workflow observability is added later, connect it to persisted backend execution events and distinguish real events from simulated animations.
