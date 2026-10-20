# Architecture Decisions

- PostgreSQL is the relational system of record; ChromaDB is the vector store; pgvector is excluded.
- Authentication uses server-side sessions, never JWT.
- The backend must be verified before frontend development.
- LangGraph has Knowledge, Data Analyst, and Tools & Actions specialists. Supervisor review may hand off between Knowledge and Data Analyst within a bounded workflow; it never repeats tools/actions.
- Tavily is optional. If `TAVILY_API_KEY` is absent, public web search is not attempted.
- Public URL reading uses `httpx` and BeautifulSoup, blocks non-public DNS targets, non-standard ports, redirects, non-text content, and oversized responses. JavaScript-rendered pages are not supported.
- DOCX ingestion extracts paragraphs and native tables. Structured analysis uses the first native table.
- PDF/image structured analysis only accepts clearly delimited table-like text; arbitrary prose is not converted into data.
- Image descriptions and audio transcripts are shared ingestion capabilities, persisted in `FileExtraction`, chunked, embedded and indexed for retrieval.
- Composio provides authenticated app tool wrappers and execution. The application still owns tool allowlisting, user scoping, approval state, execution orchestration, result persistence and failure handling.
- Only supported Gmail/Google Drive/Google Sheets action-name patterns are exposed. Write actions require explicit persisted approval; destructive/unrecognized actions are denied.
- External provider side effects cannot be atomic with the database transaction; task events record attempts and outcomes.
