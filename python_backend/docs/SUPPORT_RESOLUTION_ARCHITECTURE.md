# Support Resolution Architecture & RAG Engineering Notes

> Engineering record for the AI Workspace Copilot support-resolution RAG pipeline. This document captures the implemented approach, the reasoning behind it, the observed regression results, and a reusable method for building context-aware LLM applications. It is an engineering record, not a claim that retrieval quality has been benchmarked or that generated answers are automatically factually correct.

## 1. The problem we are solving

A support-resolution agent must do more than embed documents, search a vector database, paste the top chunks into a prompt, and ask an LLM to write a reply. That simple pipeline often fails because:

- A customer describes a problem in conversational language while the policy uses formal terminology.
- A long message dilutes the key issue and important search terms.
- Semantic search can miss exact identifiers, amounts, policy names, category labels, and other lexical matches.
- A relevant document can still produce irrelevant or duplicate chunks.
- The highest-ranked passages may not collectively cover all parts of the customer's question.
- Too much context increases cost and can bury the important evidence; too little context omits conditions and exceptions.
- A fluent answer can still skip part of the question, make an unsupported promise, or confuse a policy rule with a verified customer-specific fact.

The design therefore treats RAG as an evidence-selection and answer-quality pipeline, not as a vector-search feature.

## 2. End-to-end support-resolution graph

```text
Supervisor
  -> understand_ticket (existing Triage Agent)
  -> retrieve_operational_data
       -> owner-scoped customer history / duplicate detection
       -> read-only operational lookup when the existing query/identifier gate permits it
  -> retrieve_knowledge
       -> deterministic ticket query decomposition (up to 3 variants)
       -> vector retrieval + BM25 retrieval for each query
       -> per-query RRF fusion
       -> lexical reranking / relevance filtering (inside the shared retrieval service)
       -> query-level RRF across query variants (no second lexical rerank)
  -> process_evidence
       -> normalize, validate provenance, remove empty/duplicate passages
       -> select at most 8 evidence items
  -> operational_lookups (read-only)
  -> build_context
       -> separate policy/document evidence from operational records
       -> enforce bounded generation context
  -> generate_response
       -> initial draft and bounded editorial refinement
       -> customer-response length enforcement
  -> evaluate_response
       -> deterministic safety/completeness checks
       -> safe fallback if evaluation fails
  -> human_review_gate
       -> draft remains pending human approval before delivery
```

This graph is a LangGraph subgraph entered through the Supervisor. It does not replace deterministic ticket triage, ticket persistence, customer-history services, or the human-review/delivery workflow.

## 3. Document ingestion and chunking

The current ingestion implementation uses:

- **Chunk size:** 1,200 characters.
- **Chunk overlap:** 200 characters.
- **Boundary handling:** when possible, a chunk end is moved to a nearby newline boundary rather than splitting blindly at the maximum character count.
- **Metadata:** chunks retain file/document identity, chunk index, ownership/scope metadata, and source-location metadata used for filtering and citations.
- **Indexing:** document chunks are staged and activated in both dense-vector and lexical retrieval stores as part of the ingestion/versioning flow.

The overlap reduces the chance that a rule and its qualifying condition land on opposite sides of a chunk boundary. It also creates duplicate or near-duplicate passages, which is why deduplication is required after retrieval.

These values are current implementation defaults, not universally optimal settings. Chunking should be tuned against the document types and a labeled retrieval dataset. Character counts are not equivalent to model tokens.

## 4. Retrieval is hybrid, not vector-only

### 4.1 Dense vector retrieval

The vector index retrieves semantically similar chunks. It helps when the ticket and policy express the same concept using different words. For example, a customer may say "money has not come back" while the policy says "refund settlement to the original payment instrument".

The Chroma adapter converts its distance into a bounded monotonic score using `1 / (1 + max(distance, 0))`. This is a ranking score, not a calibrated probability of relevance.

### 4.2 Lexical retrieval with BM25 / SQLite FTS5

The lexical index uses SQLite FTS5. Query terms are tokenized while retaining useful identifiers and technical tokens (including forms containing `_`, `+`, `#`, dots, or hyphens). The query builder quotes individual terms and joins them with `OR` to broaden candidate recall; FTS5's BM25 ordering ranks the matching chunks.

Lexical retrieval is important for exact policy phrases, amounts, category names, product identifiers, order/payment references, and terms that embeddings may blur together.

### 4.3 Reciprocal Rank Fusion (RRF)

Vector and BM25 scores are not directly comparable. The hybrid stage therefore combines rank positions rather than adding raw scores. For a result at rank `r`, the contribution is:

`1 / (rrf_k + r)`

The current default is `rrf_k = 60`. Contributions from the dense and lexical result lists are accumulated for the same chunk identity, then the fused candidates are sorted and capped. This lets a chunk rank well when either retrieval method finds it strongly, without assuming the two systems' raw scores share a scale.

### 4.4 Lightweight lexical reranking

Hybrid candidates receive a second, query-aware ranking pass. The current score components are:

- **Term coverage (55%):** fraction of query terms found in the searchable chunk text and source/path metadata.
- **Path coverage (25%):** fraction of query terms found in filename/path/source metadata. This helps relevant policy files surface when their names carry strong signals.
- **Exact phrase bonus (+0.25):** added when the normalized full query phrase occurs in searchable text.
- **Prior-rank contribution (20%):** `1 / (60 + prior_rank)`.

The implementation also applies a shared relevance gate after ranking. The score is a deterministic ranking heuristic; it is not a probability, semantic entailment score, or calibrated confidence. It is intentionally lightweight and does not use a cross-encoder.

### 4.5 Why the stages are separate

- Dense retrieval improves semantic matching.
- BM25 improves exact-term and identifier matching.
- Per-query RRF combines the two candidate rankings without mixing incompatible raw scores.
- Lexical reranking improves ordering using the ticket query and document metadata.
- Query-level RRF combines evidence found by different query variants.

A previous support-resolution implementation effectively applied lexical reranking twice. The current support-resolution retrieval path consumes the shared retrieval service's ranked results and applies a separate RRF across query variants instead of rerunning the lexical reranker. This avoids unintentionally amplifying the same lexical heuristic twice.

## 5. Query decomposition for ticket retrieval

The support-resolution query builder is deterministic and bounded; it does not ask an LLM to invent alternate queries.

For a ticket, it creates up to three deduplicated variants:

1. **Original query:** subject plus body, retained first and capped at 8,000 characters.
2. **Subject query:** the subject alone, capped at 500 characters.
3. **Focused-term query:** up to 12 unique, non-stopword terms extracted from the body, capped at 500 characters. Numeric-only tokens are excluded.

The original query preserves the full customer meaning. The subject variant emphasizes the issue label. The focused-term variant reduces conversational noise and can improve matching for the core concepts. Duplicate normalized queries are removed.

For each query variant, support-resolution retrieval requests up to 16 candidates and an 8-result ranked set from the shared retrieval service. The query-level fusion stage merges the ranked lists and keeps up to 8 candidates. The exact behavior is bounded in code; do not assume that three queries always produce 24 unique results.

This technique improves the opportunity to find evidence across different phrasings. It does **not** prove higher recall until measured on labeled tickets.

## 6. Evidence processing and provenance

Retrieved candidates are not sent to the model unchanged. The evidence processor:

- Rejects empty passages.
- Deduplicates using file identity, source location, and a SHA-256 digest of normalized passage content.
- Normalizes source name, citation, rank, and score.
- Records whether provenance is complete or partial.
- Generates a stable short source identifier from file/location/content identity.
- Retains at most 8 evidence items for the support-resolution evidence set.
- Reports counts for input, accepted, selected, empty, duplicate, source, missing-file, missing-location, and partial-provenance items.

This is important because a passage without source identity or location may be useful text but is weaker evidence: the system cannot reliably show the reviewer where it came from.

The persisted evidence manifest is metadata-oriented. It is designed to support traceability without copying entire source documents into execution traces.

## 7. Context construction and grounding boundaries

The context builder assembles a structured generation input rather than concatenating arbitrary retrieved text. It keeps distinct concepts separate:

- Customer ticket content and explicit identifiers.
- Triage category, priority, signals, and missing-information findings.
- Bounded customer history.
- Retrieved policy/document evidence with source citations.
- Operational lookup results, when available and permitted.
- Recommended next action and relevant workflow state.

Important grounding rules:

1. **Policy evidence is not customer-specific proof.** A policy may state what a customer is eligible for, but an order/payment system must confirm whether the customer's actual event meets the conditions.
2. **Operational records are not knowledge-base documents.** Customer history and live order/payment results remain separate from the indexed policy corpus.
3. **Do not invent identifiers.** The context builder exposes only identifiers explicitly present in source metadata or ticket text.
4. **Do not infer a completed action from eligibility.** A policy entitlement does not prove that a refund, wallet credit, or other action has been issued.
5. **Read-only integrations only.** Ticket content cannot trigger arbitrary external write actions through retrieval.
6. **Preserve provenance.** Evidence is passed with its source/citation so reviewers and downstream response logic can distinguish policy passages.

The support-resolution evidence context is capped at an estimated 3,500 tokens. The broader generation context has a separate 5,000-token ceiling (character-derived budgeting, approximately four characters per token), preserving ticket fields and bounding operational payloads and evidence. These are conservative safeguards, not exact tokenizer measurements. Truncation and included-evidence diagnostics are recorded.

The general retrieval context builder also supports a character cap (12,000 characters by default) and stable source citations. These are separate boundaries for different call paths; do not treat them as one shared token budget.

## 8. Generation, refinement, and response evaluation

### 8.1 Draft generation and refinement

The generation stage creates a customer-facing draft from the prepared context. It can perform a bounded editorial refinement pass to improve relevance/completeness against the original customer message. The implementation records model identity, prompt/context fingerprints, context size, and provider token usage when returned by the provider. It does not persist raw prompts or full generation context in trace metadata.

Customer-facing output is capped at 600 characters by the support-resolution generation layer. Refinement is not a substitute for evidence retrieval or verification of operational facts.

### 8.2 Deterministic response evaluation

The evaluator checks response safety and completeness, including whether the response addresses the customer's questions and avoids internal-policy/approval leakage. These checks are deterministic heuristics; they do not prove that every factual statement is entailed by the retrieved evidence.

If evaluation fails, the workflow creates and evaluates a safe fallback response rather than trusting a failed draft. The trace records the evaluation outcome and fallback path.

A recent late-delivery regression is a useful example of why this layer matters: the correct compensation policy passages were retrieved and included in context, but the first generated response did not answer the compensation/timeline question. The evaluator rejected it for question completeness, and the fallback was too generic. The generation/refinement path was subsequently improved; the latest regression screenshot showed a response stating the 21–40 minute policy bracket and the 100% delivery-fee refund plus ₹50 wallet credit. This is evidence from a small smoke test, not a statistically valid benchmark.

### 8.3 Human review remains mandatory

A generated draft is not sent automatically. The review gate preserves pending human review and delivery eligibility. Approving a response is the explicit action that permits the configured callback/delivery workflow. Retrieval or generation success must never bypass this gate.

## 9. Retrieval evaluation: Recall@K, Precision@K, MRR, nDCG@K

The code includes metric helpers in `app/agents/support_resolution/evaluators/retrieval_metrics.py`. These functions calculate metrics for a labeled retrieval run; their existence does not mean the project has completed a benchmark.

Given:
- `retrieved_ids`: ordered chunk/source IDs returned by retrieval,
- `relevant_ids`: the gold set of chunk/source IDs labeled relevant to the ticket,
- `K`: evaluation cutoff,

the helper calculates:

- **Recall@K:** relevant retrieved items in the top K divided by all labeled relevant items. Answers: "How much of the known relevant evidence did we find?"
- **Precision@K:** relevant items in the top K divided by K. Answers: "How much of the retrieved top-K set was relevant?"
- **MRR (Mean Reciprocal Rank for a single query):** reciprocal of the rank of the first relevant result. Answers: "How early did the first useful passage appear?" Aggregate across queries to obtain mean reciprocal rank.
- **nDCG@K:** discounted cumulative gain normalized by the ideal ranking. The current helper uses binary relevance, so relevant items contribute 1 and irrelevant items 0. Graded relevance can be added if the benchmark labels support it.

### Recommended benchmark protocol

Create a versioned evaluation dataset. Each case should include:

- Ticket subject/body and relevant metadata.
- Workspace/document corpus snapshot or version.
- Gold relevant document IDs and chunk IDs (or a stable mapping that survives re-indexing).
- Relevance labels, ideally graded where a passage is essential, supporting, or merely related.
- Expected policy facts/answer criteria and required verification steps.
- A record of the retrieval configuration and code revision.

Run the same dataset against these ablations:

1. Vector-only.
2. BM25-only.
3. Hybrid vector + BM25 with RRF.
4. Hybrid + lexical reranking.
5. Hybrid + reranking + ticket query decomposition + query-level RRF.

Compare Recall@K, Precision@K, MRR, and nDCG@K at the same K values. Also record retrieval latency, candidate counts, and evidence/context token counts. Keep a fixed holdout set so tuning does not overfit the examples used during development.

For answer quality, separately label whether the response:
- Answers every explicit customer question.
- Uses the correct policy rule and its conditions/exceptions.
- Distinguishes policy eligibility from verified customer-specific facts.
- Includes correct values, timelines, and next steps.
- Avoids unsupported promises and internal-only information.
- Cites or can be traced to supporting evidence.

Retrieval metrics and answer-quality metrics must be reported separately. High Recall@K does not guarantee a correct answer; a good answer can also fail if retrieval missed a critical exception.

## 10. Observability and diagnostics

The support-resolution execution trace is intended to explain what happened without storing full sensitive prompts or document bodies. Current diagnostics include:

- Per-node elapsed time.
- Per-query elapsed time and query count/character counts.
- Vector/BM25/RRF/reranked candidate counts, ranks, scores, and source methods.
- Reranker score components.
- Query-level fusion diagnostics.
- Evidence accepted/selected/rejected/duplicate counts and provenance completeness.
- Selected evidence manifest with stable source IDs and source locations.
- Context character count, estimated token count, token budget, included evidence count, and truncation status.
- Model name and provider token usage when available.
- Prompt/context SHA-256 fingerprints rather than raw prompt/context payloads.
- Response evaluation checks, issues, fallback status, refinement attempts, and sanitized generation diagnostics where available.

Do not log raw customer messages, raw prompts, full retrieved passages, access tokens, or unsanitized provider exception text in trace metadata. Diagnostics should be sufficient to debug stages and compare runs without turning the trace into a second copy of the customer's documents.

## 11. What the recent CraveKart regression demonstrated

Three webhook-created policy tickets were run against the CraveKart v2.1 policy documents (effective 1 November 2026):

| Scenario | Observed result | What it validates / remaining caveat |
|---|---|---|
| UPI refund not received | Draft explains refund to the original UPI method and the 1–2 business-day policy timeline; asks for order/cancellation reference. | Policy retrieval and response generation worked. The test did not provide a verified payment/order record, so it should not claim that the refund was actually initiated or processed. |
| Delivery 35 minutes late | Draft states the 21–40 minute bracket, 100% delivery-fee refund, and ₹50 wallet credit. | Correct policy passage was retrieved and reflected in the answer. Actual eligibility still depends on OMS timestamps and policy conditions. |
| Missing item worth ₹240 | Draft states the item-value refund and that a photo is recommended, not mandatory, with claim-history conditions. | Policy grounding worked. The category displayed as Shipping, while the policy taxonomy suggests Order Issues; category mapping needs correction/verification. |

Across the screenshots, each ticket displayed 8 selected evidence sources, `Draft quality: Passed`, a recorded processing duration (approximately 60.0s, 31.0s, and 45.78s in the shown runs), `Human review required`, and delivery status `Not sent`. These are observations from three manual regression examples, not aggregate performance metrics.

Two follow-up gaps were visible:

- **Category mapping:** missing-item tickets were classified as Shipping instead of the policy taxonomy's Order Issues. Confirm taxonomy mapping in triage/category normalization.
- **Verification requirements:** the Insights panel showed no additional verification requirements even where customer-specific OMS/payment checks were still necessary. The insights contract/UI should distinguish "no extra evidence requirement recorded" from "customer-specific operational verification completed".

The screenshots do not prove that an OMS lookup was performed or that a refund/credit was issued. Keep these states explicit in future tests.

## 12. Reusable engineering workflow for future RAG applications

When building a new RAG-backed feature, use this sequence rather than starting and ending with embeddings:

1. **Define answerability and evidence rules.** Identify what source can prove each fact. Separate static policy/knowledge from live customer/account/transaction state.
2. **Build a representative gold set first.** Collect realistic user queries and label the relevant documents/passages and expected answer criteria.
3. **Ingest with provenance.** Preserve owner/tenant scope, document version, source location, chunk identity, and lifecycle status.
4. **Tune chunking empirically.** Start with bounded chunks and overlap, then inspect whether rules, exceptions, tables, and definitions remain coherent.
5. **Use complementary retrieval.** Combine semantic retrieval with lexical search when exact terms, IDs, amounts, and policy labels matter.
6. **Fuse rankings rather than raw scores.** Use rank fusion when retrieval systems have incomparable score scales.
7. **Decompose complex queries carefully.** Keep the original query; add a small number of focused variants. Do not allow rewriting to invent facts or identifiers.
8. **Rerank and filter.** Prefer transparent, inspectable scoring initially. Add a cross-encoder or learned reranker only when labeled evaluation shows a need and latency/cost are acceptable.
9. **Deduplicate and validate evidence.** Remove empty/repeated passages and require stable provenance for citations.
10. **Build bounded structured context.** Preserve source attribution, prioritize essential evidence, track truncation, and separate operational facts from knowledge-base policy.
11. **Generate against explicit criteria.** Require the model to answer every question, respect conditions/exceptions, and state when verification is pending.
12. **Evaluate the answer.** Use deterministic checks for known failure modes and a labeled human/semantic evaluation set for deeper correctness.
13. **Fail safely.** If evidence is absent, conflicting, or insufficient, ask for missing information or escalate rather than fabricate.
14. **Observe each stage.** Record counts, timings, IDs, ranks, score components, provenance, context size, and evaluation outcomes while avoiding sensitive payload logging.
15. **Benchmark before claiming gains.** Compare ablations on the same holdout dataset and report metrics, latency, and cost.

## 13. Current implementation status and limitations

### Implemented

- 1,200-character chunks with 200-character overlap and newline-aware boundaries.
- Chroma dense-vector retrieval and SQLite FTS5/BM25 lexical retrieval.
- Hybrid RRF fusion (`rrf_k=60`) and lightweight lexical reranking.
- Deterministic ticket query decomposition (up to three variants).
- Query-level RRF across decomposed queries without a second lexical rerank.
- Owner/workspace/document scoping and active/completed-document eligibility checks in the retrieval path.
- Evidence normalization, deduplication, source IDs, provenance diagnostics, and bounded selection.
- Bounded, source-attributed context construction and separate operational lookup payload handling.
- Draft generation/refinement, response length cap, deterministic safety/completeness evaluation, safe fallback, and mandatory human review.
- Retrieval metric helper functions for Recall@K, Precision@K, MRR, and nDCG@K.
- Trace diagnostics for retrieval, evidence, context, generation, and response evaluation.

### Not yet demonstrated / limitations

- No completed labeled benchmark establishes that hybrid retrieval, query decomposition, or reranking improved Recall@K, Precision@K, MRR, or nDCG@K by a particular amount.
- The current reranker is lexical and heuristic, not a cross-encoder or learned semantic reranker.
- Deterministic response checks do not prove full factual entailment or policy compliance.
- The three CraveKart tests are regression smoke tests, not a representative benchmark.
- End-to-end latency and token usage need repeated measurement across a representative workload before publishing averages or percentiles.
- Support time saved, deflection, auto-resolution, and customer satisfaction must not be claimed until reliable outcome events and a manual baseline are collected.
- Category normalization and explicit operational-verification status need follow-up based on the latest regression observations.

## 14. Key source files

| Responsibility | Source |
|---|---|
| Document chunking and indexing | `app/services/document_ingestion.py` |
| Dense retrieval | `app/services/retrieval/vector.py` |
| BM25 / FTS5 retrieval | `app/services/retrieval/bm25.py` |
| Hybrid RRF | `app/services/retrieval/hybrid.py` |
| Lexical reranking | `app/services/retrieval/reranking.py` |
| General retrieval orchestration | `app/services/retrieval_service.py` |
| Support-resolution query decomposition | `app/agents/support_resolution/services/query_rewriter.py` |
| Support-resolution retrieval orchestration | `app/agents/support_resolution/services/retrieval_service.py` |
| Query-level rank fusion | `app/agents/support_resolution/services/reranking_service.py` |
| Evidence processing | `app/agents/support_resolution/services/evidence_processor.py` |
| Evidence/context preparation | `app/agents/support_resolution/services/context_builder.py` |
| Support-resolution graph | `app/agents/support_resolution/graph.py` |
| Response generation | `app/agents/support_resolution/nodes/generate_response.py` |
| Response evaluation | `app/agents/support_resolution/services/response_evaluator.py` |
| Retrieval metrics | `app/agents/support_resolution/evaluators/retrieval_metrics.py` |
| Human-review safeguards | `app/agents/support_resolution/evaluators/review_gate.py` |

---

**Documentation note:** Keep this as the detailed engineering record during active development. When consolidating the final public documentation, extract the stable architecture and user-facing flow into the smaller planned README set; retain benchmark results and implementation history in an engineering/design note rather than duplicating every development README.