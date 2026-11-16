"""Small Redis cache for stable metadata only; cache failures never break requests."""

from __future__ import annotations

import json
import logging
from typing import Any

from redis import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)
_client: Redis | None = None


def _redis() -> Redis:
    global _client
    if _client is None:
        _client = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
    return _client


def _cache_namespace(key: str) -> str:
    """Return a low-cardinality cache namespace without exposing user IDs."""
    parts = key.split(":")
    return ":".join(parts[:3]) if len(parts) >= 3 else parts[0]


def get_json(key: str) -> Any | None:
    """Read JSON from Redis and log whether the cache supplied the value."""
    namespace = _cache_namespace(key)
    try:
        value = _redis().get(key)
        if value is None:
            logger.info("Cache MISS source=redis namespace=%s", namespace)
            return None
        logger.info("Cache HIT source=redis namespace=%s", namespace)
        return json.loads(value)
    except Exception:
        logger.warning(
            "Cache READ_FAILED source=redis fallback=application_store namespace=%s",
            namespace,
            exc_info=True,
        )
        return None


def set_json(key: str, value: Any, ttl_seconds: int = 900) -> None:
    try:
        _redis().setex(key, ttl_seconds, json.dumps(value, separators=(",", ":")))
    except Exception:
        logger.warning(
            "Cache WRITE_FAILED source=redis namespace=%s",
            _cache_namespace(key),
            exc_info=True,
        )


def delete_pattern(pattern: str) -> None:
    try:
        client = _redis()
        keys = list(client.scan_iter(match=pattern, count=200))
        if keys:
            client.delete(*keys)
    except Exception:
        logger.warning(
            "Cache INVALIDATION_FAILED source=redis namespace=%s",
            _cache_namespace(pattern),
            exc_info=True,
        )
