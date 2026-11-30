# Configuration changes

- `docker-compose.yml` now takes `REDIS_URL` from the root `.env` for API,
  Celery Worker, and Celery Beat, defaulting to local Docker Redis.
- Qdrant is explicitly included as a local Docker service with a persistent
  `qdrant_data` volume. API, Worker, and Beat use the configurable Qdrant URL.
- `.env.example` documents local defaults and the Upstash TCP URL format.
- `python_backend/README.md` documents local Docker, temporary Upstash testing,
  and managed production configuration.

Copy `.env.example` to `.env`, then replace placeholder secrets.
Do not commit `.env`.
