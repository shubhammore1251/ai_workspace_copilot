# Redis and Celery setup

Redis is defined once in the repository-root `docker-compose.yml`, alongside
PostgreSQL and Adminer. Do not keep a second Compose file in `python_backend/`.

## Local development

1. Add the Redis service and `awc_redis_data` volume to the root Compose file.
2. Start infrastructure from the repository root: `docker compose up -d postgres adminer redis`.
3. Set `REDIS_URL=redis://localhost:6379/0` in `python_backend/.env`.
4. Start the API and Celery worker from `python_backend/` using the commands below.

```bash
uvicorn app.main:app --reload
celery -A app.workers.celery_app:celery_app worker --loglevel=INFO --concurrency=2
```

The API uses Redis-backed SlowAPI storage, so rate limits are shared across API
processes. `app.core.redis` exposes one process-wide async Redis client and
TTL-required JSON cache helpers (`cache_get`, `cache_set`, `cache_delete`). Use
those helpers only for ephemeral cache/coordination data. PostgreSQL remains the
source of truth. Celery uses the same Redis URL as broker and result backend.

If API/worker containers are later added to the root Compose project, set their
`REDIS_URL` to `redis://redis:6379/0` (the Compose service DNS name), not localhost.
