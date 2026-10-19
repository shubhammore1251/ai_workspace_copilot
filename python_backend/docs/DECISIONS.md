# Architecture Decisions

- PostgreSQL is the relational system of record.
- ChromaDB is the vector store; pgvector is excluded.
- Authentication uses server-side sessions, never JWT.
- The backend must be verified before frontend development.
- Both frontend and backend belong to one repository.
