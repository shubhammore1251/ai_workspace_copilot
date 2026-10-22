# AI Workspace Copilot — Backend

## Setup

Requires Python 3.11 or newer and PostgreSQL. From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Create `.env` (do not commit it) and configure at least `DATABASE_URL`, `OPENAI_API_KEY`, and the Backblaze B2 settings for file storage. The full setting names and defaults are defined in `app/core/config.py`. A blank template is provided in `.env.example`.

## Database migration

Back up the database first, then apply migrations:

```bash
alembic upgrade head
```

The new `2a9d4f7c1e60` migration adds file provenance/artifact metadata to `file_records`. Existing file records receive safe defaults. Do not use `alembic downgrade` on production without a verified backup; downgrade removes the added metadata.

## Run

```bash
uvicorn app.main:app --reload
```

Health: http://127.0.0.1:8000/api/v1/health

API documentation: http://127.0.0.1:8000/docs

## Tests

```bash
pytest -q
```

See `docs/DATA_ANALYST_AGENT.md` for analysis capabilities, artifact persistence, file support, and limitations. See `docs/BACKEND_API_TEST_RUNBOOK.md` for the broader API verification flow.
