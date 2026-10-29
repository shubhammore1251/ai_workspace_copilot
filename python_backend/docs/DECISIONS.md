# Architecture Decisions

- **Product focus:** support-ticket resolution grounded in company knowledge. Workspace chat is a supporting knowledge interface; the project is not a general collection of unrelated agents.
- **System of record:** PostgreSQL stores users, sessions, conversations, file metadata, integration events, and tickets. Chroma stores dense vectors; the BM25 service stores lexical index data.
- **Authentication:** opaque server-side sessions with CSRF/Origin validation; never JWT.
- **Agents/workflows:** Supervisor, Knowledge Agent, deterministic Triage Agent, Support Resolution graph, and the existing Tools & Actions capability. Data Analyst and GitHub/repository agent workflows are retired.
- **Ticket knowledge boundary:** ticket/customer/triage/draft records remain operational database data by default. The ticket subject/body form a retrieval query against approved, indexed workspace documents. Historical-ticket vector search is not implicitly enabled.
- **Retrieval:** the current pipeline combines vector retrieval and BM25 with reciprocal-rank fusion, a deterministic lightweight reranker, and bounded context assembly. This is an implementation choice to evaluate, not a measured quality improvement until benchmarked.
- **Human review:** response generation stops at the review gate. `approve` means approved for manual sending and does not send a customer message.
- **Tool actions:** connected-account tools are user-scoped. External write actions are disabled until a dedicated approval mechanism is implemented. Provider side effects cannot be atomic with PostgreSQL transactions.
- **Web research:** Tavily is optional. Public URL reading blocks non-public DNS targets, non-standard ports, redirects, non-text content, and oversized responses; JavaScript-rendered pages are not supported.
- **Schema changes:** use reviewed Alembic revisions for versioned/production schema evolution. The model-to-database synchronizer is a development convenience with dry-run default and explicit destructive authorization. The reset script is for disposable development databases only.
- **Metrics:** dashboard values must be derived from stored records. Average response time, auto-resolution rate, and time-saved claims are withheld until reliable timestamps/outcomes and an evaluation baseline exist.
