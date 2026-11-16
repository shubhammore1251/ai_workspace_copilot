"""Shared asynchronous Redis client and small cache helpers.

PostgreSQL remains the source of truth. Use these helpers only for ephemeral
cache/coordination data with an explicit TTL; do not store authoritative
application records here.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

_redis: Redis | None = None
logger = logging.getLogger(__name__)


def get_redis() -> Redis:
    """Return the process-wide Redis client (connections are pooled)."""
    global _redis
    if _redis is None:
        _redis = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            health_check_interval=30,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
    return _redis


async def ping_redis() -> bool:
    """Check Redis connectivity; raises RedisError on connection failure."""
    return bool(await get_redis().ping())


async def cache_get(key: str) -> Any | None:
    """Read a JSON cache value and log hit/miss without exposing key values."""
    namespace = ":".join(key.split(":")[:3])
    try:
        value = await get_redis().get(key)
        if value is None:
            logger.info("Cache MISS source=redis namespace=%s", namespace)
            return None
        logger.info("Cache HIT source=redis namespace=%s", namespace)
        return json.loads(value)
    except Exception:
        logger.warning(
            "Cache READ_FAILED source=redis fallback=caller namespace=%s",
            namespace,
            exc_info=True,
        )
        raise


async def cache_set(key: str, value: Any, *, ttl_seconds: int) -> None:
    """Write a JSON cache value with a mandatory positive TTL."""
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be greater than zero")
    serialized = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    await get_redis().set(key, serialized, ex=ttl_seconds)


async def cache_delete(key: str) -> int:
    """Delete a cache key and return the number of removed keys."""
    return int(await get_redis().delete(key))


async def close_redis() -> None:
    """Close the shared connection pool during application shutdown."""
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
