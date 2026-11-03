# Implementation Status

## Core backend
- [x] FastAPI app, PostgreSQL models, and Alembic migration history
- [x] Session-based authentication, CSRF/Origin validation, and database-backed session revocation
- [x] Owner-scoped file metadata, object-storage integration, extraction, ingestion status, and deletion flow
- [x] Chroma vector retrieval and BM25 lexical retrieval
- [x] Hybrid fusion, lightweight reranking, and bounded context assembly
- [x] Supervisor graph for conversation routing
- [x] Knowledge Agent with optional configured web search and public-URL reader
- [x] Tools & Actions with user-scoped, read-only integration discovery; external writes disabled
- [x] Support-ticket creation, deterministic triage, duplicate detection, and customer-history context
- [x] Supervisor-routed support-resolution graph with workspace retrieval, draft generation/fallback, evidence metadata, and human-review gate
- [x] Modular support-resolution graph with ticket understanding, operational-data retrieval, query decomposition, knowledge retrieval, evidence processing, context construction, response generation, evaluation, and review gate
- [x] Query-level Reciprocal Rank Fusion across decomposed ticket queries without applying lexical reranking twice
- [x] Structured retrieval/evidence/context diagnostics and per-node/per-query elapsed-time tracing
- [x] Deterministic response safety/completeness evaluator with safe fallback and retrieval metric helpers (Recall@K, Precision@K, MRR, nDCG@K)
- [x] External ticket webhook authenticated with client ID/client secret and idempotent external event handling
- [x] Ticket listing filters for status, priority, category, source, and search
- [x] User-scoped dashboard summary API with persisted counts, seven-day incoming volume, category counts, and recent ticket activity
- [x] Development schema synchronizer preview/apply flow, plus guarded development schema reset script

## Explicitly retired / not implemented
- [x] Data Analyst agent is not part of the current architecture
- [x] GitHub/repository intelligence agent is not part of the current architecture
- [ ] Historical tickets are not automatically indexed for vector search
- [ ] Automated email sending is not performed by the ticket approval endpoint
- [ ] Average response time and auto-resolution metrics are not exposed as real dashboard values because reliable event timestamps/outcomes are not currently stored

## Verification still required
- [ ] Run the complete test suite in the project's Python 3.11 virtual environment with `pip install -e ".[dev]"`
- [ ] Run API integration tests against a disposable PostgreSQL database
- [ ] Verify the development schema sync dry-run against the current database before applying changes
- [ ] Verify upload → ingestion → retrieval → cited chat response with a real indexed document
- [ ] Verify ticket webhook → triage → retrieval evidence → draft → review transitions
- [ ] Verify cross-user retrieval isolation and webhook duplicate handling under concurrent requests
- [ ] Run provider-backed smoke tests for configured B2, OpenAI, Tavily, and Composio integrations
- [ ] Curate labeled support-ticket/evidence benchmark data and benchmark vector-only, BM25-only, hybrid, and hybrid-plus-reranking retrieval before claiming retrieval-quality gains
- [ ] Measure support handling time against a manual baseline before claiming time saved

Syntax compilation alone does not verify database/provider behavior. No benchmark improvement percentages are claimed in this document.

## Support-resolution observability update (2026-11-03)
- [x] Removed duplicate reranking in the support-resolution graph; retrieval service results are now consumed as the authoritative ranked set.
- [x] Added content-free candidate diagnostics for vector, BM25, RRF and reranked stages, including stable candidate IDs, ranks, scores and source methods.
- [x] Added reranker score-component diagnostics (term coverage, path coverage, phrase bonus and prior-rank contribution).
- [x] Added support-resolution trace manifests for selected evidence and bounded knowledge-context size/truncation.
- [x] Added provider-reported token usage capture for initial generation and each refinement attempt when the model response exposes usage metadata.
- [ ] Run targeted and full regression suites in the project's Python 3.11 environment; this uploaded-code audit environment lacks project dependencies and uses Python 3.13.
- [ ] Build and run labeled retrieval/response evaluation datasets; no quality improvement is claimed until benchmarked.
