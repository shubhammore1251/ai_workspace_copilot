#!/bin/sh
set -eu

# Background jobs run inside the API through Inngest: one process is enough.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"