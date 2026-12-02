#!/bin/sh
set -eu

PROCESS_TYPE="${PROCESS_TYPE:-api}"

case "$PROCESS_TYPE" in
    api)
        exec uvicorn app.main:app \\
            --host 0.0.0.0 \\
            --port "${PORT:-8000}"
        ;;
    worker)
        exec celery -A app.workers.celery_app.celery_app \\
            worker --loglevel=info \\
            --concurrency="${CELERY_WORKER_CONCURRENCY:-2}"
        ;;
    beat)
        exec celery -A app.workers.celery_app.celery_app \\
            beat --loglevel=info \\
            --schedule="${CELERY_BEAT_SCHEDULE_FILE:-/tmp/celerybeat-schedule}"
        ;;
    worker-beat)
        exec celery -A app.workers.celery_app.celery_app \\
            worker --beat --loglevel=info \\
            --concurrency="${CELERY_WORKER_CONCURRENCY:-2}"
        ;;
    all)
        exec python /app/process-supervisor.py
        ;;
    *)
        echo "Unknown PROCESS_TYPE: $PROCESS_TYPE" >&2
        exit 1
        ;;
esac
