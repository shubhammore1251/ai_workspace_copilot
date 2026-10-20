from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.file_record import FileRecord
from app.services.document_ingestion import get_vector_store
from app.services.retrieval.bm25 import retrieve_bm25
from app.services.retrieval.context import assemble_context
from app.services.retrieval.hybrid import retrieve_hybrid
from app.services.retrieval.reranking import rerank_hits
from app.services.retrieval.vector import retrieve_vector


def eligible_file_ids(
    db,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> list[str]:
    rows = db.scalars(
        select(FileRecord.id).where(
            FileRecord.user_id == user_id,
            FileRecord.conversation_id == conversation_id,
            FileRecord.ingestion_status == "completed",
            FileRecord.deletion_status == "active",
        )
    ).all()

    return [str(file_id) for file_id in rows]


def retrieve(
    db: Session,
    user_id: uuid.UUID,
    query: str,
    conversation_id: uuid.UUID,
    *,
    candidate_k: int = 12,
    result_k: int = 6,
    max_context_chars: int = 12000,
) -> dict:
    """Run vector + BM25 -> RRF hybrid fusion -> reranking -> context assembly."""
    if not query or not query.strip():
        raise ValueError("Query must not be empty")
    if candidate_k < 1 or result_k < 1:
        raise ValueError("Retrieval limits must be positive")

    files = eligible_file_ids(db, user_id, conversation_id)
    if not files:
        return {
            "query": query,
            "results": [],
            "context": "",
            "sources": [],
            "retrieval": ["vector", "bm25", "rrf", "reranking"],
        }

    store = get_vector_store()
    vector_hits = retrieve_vector(
        store, query, str(user_id), str(conversation_id), files, k=candidate_k
    )
    bm25_hits = retrieve_bm25(
        store, query, str(user_id), str(conversation_id), files, k=candidate_k
    )
    hybrid_hits = retrieve_hybrid(
        vector_hits, bm25_hits, limit=candidate_k
    )
    ranked_hits = rerank_hits(query, hybrid_hits, limit=result_k)
    assembled = assemble_context(ranked_hits, max_chars=max_context_chars)

    return {
        "query": query,
        "results": [
            {
                "content": hit.document.page_content,
                "metadata": hit.document.metadata,
                "score": hit.score,
                "rank": hit.rank,
                "retrieval_method": hit.source_method,
            }
            for hit in ranked_hits
        ],
        "context": assembled["context"],
        "sources": assembled["sources"],
        "retrieval": ["vector", "bm25", "rrf", "reranking"],
    }