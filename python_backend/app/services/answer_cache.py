"""Semantic cache for first-turn ticket questions.

An answer is reused only inside one bucket: same user, same ticket state, same
related history, same knowledge files, same model. Anything that changes one of
those produces a new bucket, so there is nothing to invalidate by hand.
"""

import hashlib
import json
import logging
import math
import re

from sqlalchemy import select

from app.core.cache import get_json, set_json
from app.core.config import settings
from app.llm.embeddings import TrackedOpenAIEmbeddings
from app.llm.usage import UsageContext
from app.models import FileRecord

logger = logging.getLogger(__name__)

# Bump when the ticket-chat prompt changes so older answers are not reused.
PROMPT_VERSION = 1
MAX_ENTRIES = 20
_LIVE = re.compile(r"\b(latest|current|currently|today|now|recent|news|web|online|status)\b")
_GUARD = re.compile(r"\d+|\b(?:not|no|never|without)\b|n't\b")


def normalize(question: str) -> str:
    return " ".join(question.casefold().split()).rstrip(" ?.!")


def is_cacheable(question: str) -> bool:
    return bool(normalize(question)) and not _LIVE.search(question.casefold())


def bucket_key(db, user_id, ticket, history) -> str:
    files = db.execute(
        select(FileRecord.id, FileRecord.updated_at, FileRecord.ingestion_status)
        .where(FileRecord.user_id == user_id, FileRecord.deletion_status == "active")
        .order_by(FileRecord.id)
    ).all()
    state = [
        PROMPT_VERSION, settings.open_ai_model, str(ticket.id), ticket.subject,
        ticket.body, ticket.status, ticket.priority, ticket.category, history,
        [list(row) for row in files],
    ]
    digest = hashlib.sha256(json.dumps(state, default=str).encode()).hexdigest()
    return f"awc:answer-cache:{user_id}:{digest}"


def _embed(question: str, context: UsageContext) -> list[float] | None:
    try:
        return TrackedOpenAIEmbeddings(context=context).embed_query(question)
    except Exception:
        logger.warning("Answer cache embedding failed", exc_info=True)
        return None


def _cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0


def lookup(key: str, question: str, context: UsageContext):
    """Return (answer or None, embedding to store on a miss)."""
    text = normalize(question)
    entries = get_json(key) or []
    for entry in entries:
        if entry["q"] == text:
            logger.info("Answer cache hit type=exact")
            return entry["a"], None
    vector = _embed(text, context)
    if vector:
        # Numbers and negations must match: they flip meaning but barely move vectors.
        guard = _GUARD.findall(text)
        for entry in entries:
            score = _cosine(vector, entry["v"]) if entry.get("v") else 0.0
            if score >= settings.answer_cache_similarity and _GUARD.findall(entry["q"]) == guard:
                logger.info("Answer cache hit type=semantic score=%.3f", score)
                return entry["a"], None
    return None, vector


def store(key: str, question: str, answer: str, vector: list[float] | None) -> None:
    entries = get_json(key) or []
    entries.append({"q": normalize(question), "a": answer, "v": vector})
    set_json(key, entries[-MAX_ENTRIES:], ttl_seconds=settings.answer_cache_ttl_seconds)
