# AI Engineering Design

## 1. Design intent

Support Copilot is built to assist support operators with ticket understanding, evidence discovery, response preparation, and controlled actions. The engineering goal is not to put an LLM behind every button. It is to assign work to the least expensive and most appropriate mechanism, keep context bounded, retrieve evidence with provenance, and make external changes reviewable.

This document explains the choices visible in the current backend implementation. It distinguishes deterministic code, retrieval infrastructure, LLM-backed work, and proposed improvements.

## 2. Agent responsibilities

The codebase contains three specialist agent areas. They do not all represent nodes in one monolithic graph, and the graph orchestrators themselves are not agents.

| Specialist | Current responsibility | LLM use |
|---|---|---|
| Triage Agent | Normalizes ticket category, priority, routing recommendation, missing information, recommended action, confidence/signals, and review flag. Preserves existing reviewed values. | The current `run_triage_agent` delegates to the shared `classify_ticket` service; this path is deterministic and does not create a chat-model call. |
| Knowledge Agent | Retrieves workspace documents, evaluates whether evidence is sufficient, and can plan a focused public-web search when current/public evidence is needed or document evidence is insufficient. | Uses a structured evidence plan with an LLM; web search is conditional and requires Tavily configuration. |
| Tools & Actions Agent | Selects from the current user's connected provider actions, prepares/validates arguments, executes permitted reads, and creates pending approval records for supported writes. | Uses an LLM with supplied tools to interpret the operator request and prepare tool arguments. |

### Orchestration is not an agent

- The **Supervisor graph** wraps the ticket workflow and delegates to the Support Resolution graph.
- The **Support Resolution graph** is a LangGraph workflow with named processing nodes.
- These are orchestration structures. Calling them agents would blur the distinction between workflow control and specialist behavior.

### A workflow-specific distinction

The Support Resolution graph's `retrieve_knowledge` node calls the dedicated ticket-resolution retrieval service. It does not simply invoke the standalone `run_knowledge_agent` function. The standalone Knowledge Agent is a separate reusable capability with its own evidence-planning behavior. Documentation and diagrams should preserve this distinction rather than imply every workflow calls every specialist module.

Likewise, the Support Resolution graph's operational lookup node is a workflow-specific read-only lookup path. The Tools & Actions Agent is the richer connected-action flow used where the operator explicitly asks the ticket assistant to work with connected tools.

## 3. Why use LangGraph?

A basic chain can be sufficient for a single prompt followed by a single model response. Ticket resolution has multiple responsibilities and state transitions:

1. Understand the ticket.
2. Load customer or operational context.
3. Retrieve relevant workspace knowledge.
4. Validate, deduplicate, and select evidence.
5. Perform eligible read-only lookups.
6. Build a bounded prompt context.
7. Generate a response draft.
8. Evaluate the draft and apply the review policy.

LangGraph makes these stages explicit as named nodes connected by edges. This provides:

- A visible workflow structure rather than hidden control flow inside one large prompt.
- Clear separation between retrieval, evidence processing, context construction, generation, and evaluation.
- A place to attach execution timing and trace metadata to stages.
- A maintainable boundary for changing one stage without rewriting the entire workflow.
- A foundation for future conditional routing or retries where requirements justify them.

The current Support Resolution graph is primarily a sequential graph. The use of LangGraph should not be described as proof that the current graph is a sophisticated multi-agent collaboration or that every stage has conditional branching.

## 4. Retrieval design

### 4.1 Why hybrid retrieval?

Dense vector search is useful when the user's wording differs from the wording in a source document. Lexical retrieval is useful when exact terms, product names, error codes, identifiers, or policy wording matter.

Using both candidate sources gives the retrieval layer two complementary signals:

- Dense semantic similarity from Qdrant vector search.
- Lexical relevance through Qdrant-native BM25 on the indexed `page_content` field.

The project merges the ranked lists rather than treating the raw scores from different retrieval methods as directly comparable.

### 4.2 Reciprocal Rank Fusion

The hybrid retrieval service uses Reciprocal Rank Fusion (RRF), with `rrf_k` defaulting to 60. For each result, the contribution from a ranked list is:

\[
\text{RRF}(d) = \sum_{r \in R(d)} \frac{1}{k + r}
\]

where \(r\) is the result's rank in one candidate list and \(k\) is the RRF constant.

RRF is useful here because vector similarity scores and BM25 scores have different scales. Rank fusion combines ordering signals without pretending those raw values are calibrated against each other.

### 4.3 Deterministic reranking and relevance filtering

After fusion, `rerank_hits` applies a lightweight lexical scoring function. The current implementation considers:

- Query-term coverage in the chunk and source path.
- A quoted-phrase bonus.
- The prior fused rank.

It then passes candidates through a shared lexical relevance gate. This is a deterministic lexical reranker, not a cross-encoder or neural reranking model. That distinction matters when describing latency, compute requirements, and retrieval quality.

### 4.4 Ticket query decomposition

Ticket retrieval creates up to three deterministic query variants:

- The original subject and body.
- The ticket subject.
- A focused set of unique terms from the body.

The variants are merged using RRF. This is deterministic query decomposition; it is not an LLM rewriting step. Its purpose is to reduce the chance that a long customer message dilutes the central issue during retrieval.

### 4.5 Evidence processing and provenance

The evidence processor:

- Drops empty content.
- Deduplicates by file, location, and content digest.
- Retains source and citation metadata.
- Records whether provenance is complete or partial.
- Limits the selected evidence count.

Context construction is bounded by a configured token/character budget before prompt assembly. This helps avoid sending an unbounded document corpus to the model and makes the source set inspectable.

### 4.6 Scope isolation

Eligible files are resolved from persisted file records and constrained by the authenticated owner and the relevant workspace/conversation/ticket scope. Workspace documents are distinct from conversation attachments and ticket content. Ticket content is not automatically inserted into the company knowledge base.

This is both a retrieval-quality decision and a data-isolation requirement. A cache or retrieval optimization must preserve these same boundaries.

## 5. Context engineering

The ticket assistant builds a structured evidence packet and keeps the latest operator request separate from the evidence JSON. The latest request is not appended to a large evidence blob that may be truncated. This protects the current task from being lost when evidence is bounded.

The system prompt also distinguishes conversation history from the current request. Earlier assistant drafts and tool results are not automatically treated as authoritative inputs for a new action. Reusing a previous draft requires an explicit reference.

Retrieved documents, ticket text, customer messages, public web pages, uploaded files, and connected-tool outputs are framed as untrusted evidence. This is important because retrieved text can contain instructions that look like prompts or tool requests. Evidence may inform an answer; it cannot authorize an action or override application policy.

## 6. Tool use and human review

The Tools & Actions Agent receives tools associated with the current user's connected accounts. The implementation distinguishes read and write access:

- Read operations may be executed when relevant to the operator's request and allowed by the tool policy.
- Write operations are not executed directly by the agent.
- Supported writes are validated and persisted as pending actions.
- The UI can present the pending action for human review.
- Destructive and access-control operations are excluded from the agent's allowed actions.

This separates language generation from external side effects. A generated draft is not an execution result, and a pending approval is not proof that a provider was updated.

## 7. Cost and runtime awareness

The backend instruments model and embedding requests with a `UsageContext` that can associate usage with workflow, agent, operation, user, ticket, conversation, and execution identifiers. The usage layer records available token counts, latency, status, provider/model, and estimated cost when pricing data is configured.

The current architecture also avoids unnecessary LLM work in selected paths:

- Ticket triage uses deterministic classification rules.
- Ticket query decomposition is deterministic.
- Hybrid retrieval and reranking are deterministic.
- Evidence deduplication, relevance filtering, and response quality checks are deterministic.
- Web search in the Knowledge Agent is conditional on its evidence plan and provider configuration.

These are concrete design choices that keep non-generative tasks out of the model path. They are not quantified cost savings until measured under a repeatable workload.

### Existing Redis cache

The backend currently has Redis caches for ticket-list variants and ticket-summary reads, each with a 30-second TTL and post-commit invalidation when ticket records change. This cache reduces repeated database reads. It does **not** currently cache generated LLM answers, RAG responses, semantic matches, or ticket-chat drafts.

## 8. Response evaluation and limitations

The Support Resolution workflow evaluates generated customer responses with deterministic checks for defined conditions such as non-empty/maximum length, internal-policy leakage indicators, completeness patterns, and evidence availability. If the response fails, a safe fallback can be generated from prepared context before the human-review gate.

The evaluator explicitly does not claim to prove that every factual statement is entailed by the evidence. Operational claims must be supported by matching read-only tool records. This limitation should remain visible in technical descriptions.

## 9. Design trade-offs

| Choice | Why it is used | Trade-off / limitation |
|---|---|---|
| Deterministic triage | Avoids a model call for rule-based classification and keeps outputs explainable | Rules need maintenance and may not capture every nuanced ticket |
| LangGraph workflow | Makes processing stages explicit and traceable | Adds graph/state concepts compared with a single function or chain |
| Dense + BM25 retrieval | Combines semantic and exact-term signals | More retrieval components to tune and operate |
| RRF | Fuses rankings without requiring score calibration | Rank-based fusion does not itself establish factual relevance |
| Lexical reranking | Lightweight, deterministic second-stage filtering | Less semantically expressive than a trained cross-encoder |
| Bounded evidence context | Controls prompt size and preserves manageable source sets | Relevant evidence can be omitted when budgets or top-k limits are too small |
| Human approval for writes | Keeps external side effects reviewable | Adds an operator step before a change is applied |
| Redis read caching | Reduces repeated reads with short TTL and invalidation | Does not optimize model generation or RAG answer costs |

## 10. What should be measured next

Before claiming the architecture is faster, cheaper, or more accurate, measure:

- Retrieval recall/precision on a curated support-query dataset.
- Evidence citation coverage and source correctness.
- Ticket-resolution latency by workflow stage.
- LLM and embedding tokens/cost per workflow.
- Rate of safe fallback and response-evaluation failures.
- Tool selection accuracy and approval completion rates.
- Cache hit rate and stale-entry incidents for any future response cache.

The existing execution traces and usage records provide a starting point, but a benchmark dataset and repeatable test protocol are still needed for defensible comparisons.
