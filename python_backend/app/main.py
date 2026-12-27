import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from app.core.logging_config import configure_logging

configure_logging()

from fastapi import FastAPI, Request
from starlette.responses import JSONResponse, Response
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.routes import router
from app.core.config import settings
from app.inngest_integration import register_inngest
from app.core.limiter import limiter
from app.core.redis import close_redis, ping_redis
from app.core.security import verify_csrf_token

from fastapi.middleware.cors import CORSMiddleware


logger = logging.getLogger("app.http_timing")


def _configured_frontend_origins() -> list[str]:
    origins = [
        item.strip().rstrip("/")
        for item in settings.frontend_origins.split(",")
        if item.strip()
    ]
    if not origins:
        raise RuntimeError("FRONTEND_ORIGINS must contain at least one allowed origin.")
    return origins


def _validate_production_security_settings() -> None:
    if settings.environment.strip().lower() in {"production", "prod"}:
        if not settings.secure_cookies:
            raise RuntimeError("SECURE_COOKIES must be enabled in production.")
        if len(settings.csrf_secret_key) < 32:
            raise RuntimeError(
                "CSRF_SECRET_KEY must contain at least 32 characters in production."
            )
        if len(settings.admin_mfa_encryption_key) < 32:
            raise RuntimeError(
                "ADMIN_MFA_ENCRYPTION_KEY must contain at least 32 characters in production."
            )


@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_production_security_settings()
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=_configured_frontend_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    allow_headers=[
        "Content-Type",
        "X-CSRF-Token",
        "X-Client-ID",
        "X-Client-Secret",
        "X-User-Activity",
    ],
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
        method = request.method.upper()
        path = request.url.path.removeprefix("/api/v1").rstrip("/") or "/"
        session_token = request.cookies.get(settings.session_cookie_name)
        csrf_exempt_paths = {
            "/auth/register",
            "/auth/verify-email",
            "/auth/resend-verification",
            "/auth/login",
            "/auth/forgot-password",
            "/auth/reset-password",
            "/auth/route-access",
            "/auth/verify-password-reset",
            "/auth/csrf",
            "/admin/bootstrap",
            "/integrations/webhooks/tickets",
        }
        is_public_form = path.startswith("/public/forms/")

        csrf_error = None
        if (
            method not in {"GET", "HEAD", "OPTIONS"}
            and session_token
            and path not in csrf_exempt_paths
            and not is_public_form
        ):
            origin = request.headers.get("origin", "").rstrip("/")
            allowed_origins = {
                item.strip().rstrip("/")
                for item in settings.frontend_origins.split(",")
                if item.strip()
            }
            supplied_csrf = request.headers.get("X-CSRF-Token", "")
            if not origin or origin not in allowed_origins:
                csrf_error = "Request origin not allowed"
            elif not verify_csrf_token(session_token, supplied_csrf):
                csrf_error = "CSRF validation failed"

        if csrf_error:
            response = JSONResponse(
                status_code=403,
                content={"detail": csrf_error},
            )
        else:
            response = await call_next(request)
        status_code = response.status_code

        response.headers["X-Request-ID"] = request_id
        response.headers["Server-Timing"] = (
            f"app;dur={(time.perf_counter() - started) * 1000:.2f}"
        )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        # The public ticket form exists to be embedded on customers' sites.
        if not is_public_form:
            response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )

        # Normalize JSON API responses in one place while preserving the
        # original HTTP status and all non-JSON/streaming responses.
        if (
            request.url.path.startswith("/api/v1/")
            and "application/json" in response.headers.get("content-type", "")
            and response.status_code not in (204, 304)
        ):
            body = b"".join([chunk async for chunk in response.body_iterator])
            try:
                payload = json.loads(body) if body else None
            except (json.JSONDecodeError, UnicodeDecodeError):
                payload = None

            if payload is not None:
                if isinstance(payload, dict) and all(
                    key in payload for key in ("success", "data", "error")
                ):
                    envelope = payload
                    envelope.setdefault("meta", None)
                elif response.status_code >= 400:
                    detail = (
                        payload.get("detail", payload)
                        if isinstance(payload, dict)
                        else payload
                    )
                    message = (
                        detail
                        if isinstance(detail, str)
                        else (
                            str(detail.get("message") or "Request failed")
                            if isinstance(detail, dict)
                            else "Request failed"
                        )
                    )
                    envelope = {
                        "success": False,
                        "data": None,
                        "error": {
                            "message": message,
                            "details": detail if not isinstance(detail, str) else None,
                        },
                        "meta": None,
                    }
                else:
                    meta = None
                    data = payload
                    if isinstance(payload, dict) and isinstance(
                        payload.get("items"), list
                    ):
                        items = payload["items"]
                        total = payload.get("total")
                        data = items
                        if isinstance(total, int):
                            try:
                                page_limit = int(
                                    request.query_params.get("limit", len(items))
                                )
                                page_offset = int(request.query_params.get("offset", 0))
                            except ValueError:
                                page_limit, page_offset = len(items), 0
                            meta = {
                                "pagination": {
                                    "total": total,
                                    "limit": page_limit,
                                    "offset": page_offset,
                                    "has_more": page_offset + len(items) < total,
                                    "next_cursor": None,
                                    "previous_cursor": None,
                                }
                            }
                    envelope = {
                        "success": True,
                        "data": data,
                        "error": None,
                        "meta": meta,
                    }

                envelope["status_code"] = response.status_code
                headers = dict(response.headers)
                headers.pop("content-length", None)
                headers.pop("content-encoding", None)
                return Response(
                    content=json.dumps(envelope, default=str),
                    status_code=response.status_code,
                    headers=headers,
                    media_type="application/json",
                )

            return Response(
                content=body,
                status_code=response.status_code,
                headers={
                    k: v
                    for k, v in response.headers.items()
                    if k.lower() != "content-length"
                },
                media_type=response.media_type,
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


register_inngest(app)
