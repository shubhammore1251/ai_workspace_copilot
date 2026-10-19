# AI Workspace Copilot — Backend

## Setup

Create a Python virtual environment and install development dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
cp .env.example .env
```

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
