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
    *,
    scope: str = "both",
) -> list[str]:
    """Return active indexed files for a user's workspace/chat retrieval scope."""
    statement = select(FileRecord.id).where(
        FileRecord.user_id == user_id,
        FileRecord.ingestion_status == "completed",
        FileRecord.deletion_status == "active",
    )
    if scope == "workspace":
        statement = statement.where(
            FileRecord.conversation_id.is_(None),
            FileRecord.file_role == "workspace_document",
        )
    elif scope == "conversation":
        statement = statement.where(FileRecord.conversation_id == conversation_id)
    elif scope == "both":
        statement = statement.where(
            (FileRecord.conversation_id == conversation_id)
            | (
                FileRecord.conversation_id.is_(None)
                & (FileRecord.file_role == "workspace_document")
            )
        )
    else:
        raise ValueError("scope must be 'workspace', 'conversation', or 'both'")
    rows = db.scalars(statement).all()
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
    """Search workspace policy first, then chat attachments if workspace has no hits."""
    if not query or not query.strip():
        raise ValueError("Query must not be empty")
    if candidate_k < 1 or result_k < 1:
        raise ValueError("Retrieval limits must be positive")

    store_holder = {"store": None}

    def search_scope(scope: str, scoped_conversation_id: str) -> tuple[list, list[str]]:
        files = eligible_file_ids(
            db, user_id, conversation_id, scope=scope
        )
        if not files:
            return [], files
        if store_holder["store"] is None:
            store_holder["store"] = get_vector_store()
        store = store_holder["store"]
        vector_hits = retrieve_vector(
            store, query, str(user_id), scoped_conversation_id, files, k=candidate_k
        )
        bm25_hits = retrieve_bm25(
            store, query, str(user_id), scoped_conversation_id, files, k=candidate_k
        )
        hybrid_hits = retrieve_hybrid(vector_hits, bm25_hits, limit=candidate_k)
        return rerank_hits(query, hybrid_hits, limit=result_k), files

    ranked_hits, workspace_files = search_scope("workspace", "__workspace__")
    selected_scope = "workspace"

    # Conversation attachments are a fallback, not allowed to outrank workspace
    # policies. Search them only when workspace retrieval returned no relevant hits.
    if not ranked_hits:
        ranked_hits, conversation_files = search_scope(
            "conversation", str(conversation_id)
        )
        selected_scope = "conversation"
    else:
        conversation_files = []

    if not ranked_hits:
        return {
            "query": query,
            "results": [],
            "context": "",
            "sources": [],
            "retrieval": ["vector", "bm25", "rrf", "reranking"],
            "retrieval_scope": selected_scope,
            "workspace_file_count": len(workspace_files),
            "conversation_file_count": len(conversation_files),
        }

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
        "retrieval_scope": selected_scope,
        "workspace_file_count": len(workspace_files),
        "conversation_file_count": len(conversation_files),
    }
