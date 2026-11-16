"""Redis caching and post-commit invalidation for support-ticket reads.

PostgreSQL remains authoritative. Cache failures are deliberately fail-open.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any
from uuid import UUID

from app.core.cache import delete_pattern, get_json, set_json

logger = logging.getLogger(__name__)
TICKET_LIST_TTL_SECONDS = 30
TICKET_SUMMARY_TTL_SECONDS = 30
CACHE_VERSION = "v1"


def _canonical_hash(values: dict[str, Any]) -> str:
    encoded = json.dumps(values, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def ticket_list_cache_key(user_id: UUID | str, params: dict[str, Any]) -> str:
    return (
        f"awc:tickets:list:{user_id}:{CACHE_VERSION}:"
        f"{_canonical_hash(params)}"
    )


def ticket_summary_cache_key(user_id: UUID | str) -> str:
    return f"awc:tickets:summary:{user_id}:{CACHE_VERSION}"


def get_ticket_list_cache(key: str) -> Any | None:
    return get_json(key)


def set_ticket_list_cache(key: str, value: Any) -> None:
    set_json(key, value, ttl_seconds=TICKET_LIST_TTL_SECONDS)


def get_ticket_summary_cache(key: str) -> Any | None:
    return get_json(key)


def set_ticket_summary_cache(key: str, value: Any) -> None:
    set_json(key, value, ttl_seconds=TICKET_SUMMARY_TTL_SECONDS)


def invalidate_ticket_caches(user_id: UUID | str) -> None:
    """Invalidate all cached list variants and the summary for one user."""
    user_id = str(user_id)
    delete_pattern(f"awc:tickets:list:{user_id}:*")
    delete_pattern(f"awc:tickets:summary:{user_id}:*")


def register_ticket_cache_invalidation() -> None:
    """Register once: any ORM SupportTicket write invalidates after commit."""
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    from app.models.support_ticket import SupportTicket

    if event.contains(Session, "before_flush", _collect_ticket_cache_users):
        return

    event.listen(Session, "before_flush", _collect_ticket_cache_users)
    event.listen(Session, "after_commit", _invalidate_committed_ticket_users)
    event.listen(Session, "after_rollback", _clear_ticket_cache_users)


def _collect_ticket_cache_users(session, flush_context, instances) -> None:
    from app.models.support_ticket import SupportTicket

    user_ids = session.info.setdefault("_ticket_cache_user_ids", set())
    for collection in (session.new, session.dirty, session.deleted):
        for instance in collection:
            if isinstance(instance, SupportTicket) and instance.user_id:
                user_ids.add(str(instance.user_id))


def _invalidate_committed_ticket_users(session) -> None:
    user_ids = session.info.pop("_ticket_cache_user_ids", set())
    for user_id in user_ids:
        try:
            invalidate_ticket_caches(user_id)
        except Exception:
            # Cache invalidation must never turn a committed DB write into an API
            # failure. The 30-second TTL is the final consistency bound.
            logger.warning(
                "Could not invalidate ticket cache for user %s", user_id,
                exc_info=True,
            )


def _clear_ticket_cache_users(session) -> None:
    session.info.pop("_ticket_cache_user_ids", None)
