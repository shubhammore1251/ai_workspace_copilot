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
        _client = Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
    return _client


def get_json(key: str) -> Any | None:
    try:
        value = _redis().get(key)
        return json.loads(value) if value else None
    except Exception:
        logger.debug("Redis cache read failed for %s", key, exc_info=True)
        return None


def set_json(key: str, value: Any, ttl_seconds: int = 900) -> None:
    try:
        _redis().setex(key, ttl_seconds, json.dumps(value, separators=(",", ":")))
    except Exception:
        logger.debug("Redis cache write failed for %s", key, exc_info=True)


def delete_pattern(pattern: str) -> None:
    try:
        client = _redis()
        keys = list(client.scan_iter(match=pattern, count=200))
        if keys:
            client.delete(*keys)
    except Exception:
        logger.debug("Redis cache invalidation failed for %s", pattern, exc_info=True)
