# AI Workspace Copilot

Backend: FastAPI, Pydantic, PostgreSQL, SQLAlchemy 2.x, Alembic.
Authentication: Argon2id and opaque server-side sessions; no JWT.
Vector storage: ChromaDB; no pgvector.
Workflow: LangGraph supervisor and two specialist agents.
Frontend: Next.js, implemented after backend verification.

All data access must enforce authenticated user ownership.
Agent tools must be allowlisted and bounded.
Gmail sending requires persisted, explicit approval.
