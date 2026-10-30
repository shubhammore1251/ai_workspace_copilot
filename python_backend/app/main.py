
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.routes import router
from app.core.config import settings
from app.core.limiter import limiter
from app.core.redis import close_redis, ping_redis


logger = logging.getLogger("app.http_timing")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fail fast when Redis is unavailable: rate limiting depends on shared storage.
    await ping_redis()
    try:
        yield
    finally:
        await close_redis()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler,
)

app.add_middleware(SlowAPIMiddleware)


@app.middleware("http")
async def log_http_request_timing(
    request: Request,
    call_next,
):
    started = time.perf_counter()
    request_id = str(uuid.uuid4())
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code

        response.headers["X-Request-ID"] = request_id
        response.headers["Server-Timing"] = (
            f"app;dur={(time.perf_counter() - started) * 1000:.2f}"
        )

        return response

    except Exception:
        logger.exception(
            "http_timing request_id=%s method=%s path=%s outcome=error",
            request_id,
            request.method,
            request.url.path,
        )
        raise

    finally:
        elapsed_ms = (time.perf_counter() - started) * 1000

        logger.info(
            "http_timing request_id=%s method=%s path=%s "
            "status_code=%d elapsed_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            status_code,
            elapsed_ms,
        )


app.include_router(router, prefix="/api/v1")
