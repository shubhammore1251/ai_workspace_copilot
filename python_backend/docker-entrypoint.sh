#!/bin/sh
set -eu

# Fewer glibc arenas keeps resident memory low on 512 MB instances.
export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-2}"

# Background jobs run inside the API through Inngest: one process is enough.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"