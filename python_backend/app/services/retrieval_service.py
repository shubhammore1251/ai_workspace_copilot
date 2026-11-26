from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.file_record import FileRecord
from app.services.document_ingestion import get_vector_store
from app.services.retrieval.bm25 import retrieve_all_file_chunks, retrieve_bm25
from langchain_core.documents import Document

from app.services.retrieval.base import RetrievalHit
from app.services.retrieval.context import assemble_context
from app.services.retrieval.hybrid import retrieve_hybrid
from app.services.retrieval.reranking import rerank_hits
from app.services.retrieval.vector import retrieve_vector


def _hit_diagnostics(hits: list[RetrievalHit], *, limit: int = 32) -> list[dict]:
    """Return content-free candidate diagnostics safe for persisted traces."""
    items = []
    for position, hit in enumerate(hits[:limit], start=1):
        metadata = hit.document.metadata or {}
        identity = "|".join(
            (
                str(metadata.get("file_id", "")),
                str(metadata.get("chunk_index", "")),
                hit.document.page_content or "",
            )
        )
        items.append(
            {
                "candidate_id": hashlib.sha256(identity.encode("utf-8")).hexdigest()[
                    :16
                ],
                "file_id": str(metadata.get("file_id", "")),
                "chunk_index": metadata.get("chunk_index"),
                "rank": hit.rank or position,
                "score": round(float(hit.score), 8),
                "method": hit.source_method,
                "sources": list((hit.debug or {}).get("sources", [])),
                "rerank_score_components": (hit.debug or {}).get(
                    "rerank_score_components"
                ),
            }
        )
    return items


def eligible_file_ids(
    db,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    *,
    scope: str = "both",
    ticket_id: uuid.UUID | None = None,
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
            FileRecord.ticket_conversation_id.is_(None),
            FileRecord.file_role == "workspace_document",
        )
    elif scope == "conversation":
        if ticket_id is not None:
            statement = statement.where(
                FileRecord.ticket_id == ticket_id,
                FileRecord.ticket_conversation_id == conversation_id,
                FileRecord.conversation_id.is_(None),
            )
        else:
            statement = statement.where(
                FileRecord.conversation_id == conversation_id,
                FileRecord.ticket_conversation_id.is_(None),
            )
    elif scope == "both":
        conversation_filter = (
            (FileRecord.ticket_id == ticket_id)
            & (FileRecord.ticket_conversation_id == conversation_id)
            & FileRecord.conversation_id.is_(None)
            if ticket_id is not None
            else (
                (FileRecord.conversation_id == conversation_id)
                & FileRecord.ticket_conversation_id.is_(None)
            )
        )
        statement = statement.where(
            conversation_filter
            | (
                FileRecord.conversation_id.is_(None)
                & FileRecord.ticket_conversation_id.is_(None)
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
    attachment_file_ids: list[uuid.UUID | str] | None = None,
    ticket_id: uuid.UUID | None = None,
) -> dict:
    """Search workspace policy first, then chat attachments if workspace has no hits."""
    if not query or not query.strip():
        raise ValueError("Query must not be empty")
    if candidate_k < 1 or result_k < 1:
        raise ValueError("Retrieval limits must be positive")

    # An explicitly attached file is the strongest source signal. When the user
    # asks about "this document", never allow unrelated workspace files to win
    # merely because their chunks score higher.
    requested_attachment_ids = {
        str(file_id) for file_id in (attachment_file_ids or []) if file_id
    }
    if requested_attachment_ids:
        statement = select(FileRecord.id).where(
            FileRecord.id.in_(requested_attachment_ids),
            FileRecord.user_id == user_id,
            (
                (
                    (FileRecord.ticket_id == ticket_id)
                    & (FileRecord.ticket_conversation_id == conversation_id)
                    & FileRecord.conversation_id.is_(None)
                )
                if ticket_id is not None
                else (
                    (FileRecord.conversation_id == conversation_id)
                    & FileRecord.ticket_conversation_id.is_(None)
                )
            ),
            FileRecord.ingestion_status == "completed",
            FileRecord.deletion_status == "active",
        )
        eligible_attachments = [str(value) for value in db.scalars(statement).all()]
        if not eligible_attachments:
            return {
                "query": query,
                "results": [],
                "context": "",
                "sources": [],
                "retrieval": ["vector", "bm25", "rrf", "reranking"],
                "retrieval_scope": "attachment",
                "workspace_file_count": len(
                    eligible_file_ids(db, user_id, conversation_id, scope="workspace")
                ),
                "conversation_file_count": len(
                    eligible_file_ids(
                        db, user_id, conversation_id, scope="conversation"
                    )
                ),
                "attachment_file_ids": sorted(requested_attachment_ids),
                "retrieval_diagnostics": {"attachment": {"eligible_file_count": 0}},
                "attachment_error": "The attached document is not indexed or is no longer available.",
            }

        summary_request = any(
            term in query.lower()
            for term in (
                "what is this document",
                "what does this document",
                "summarize",
                "summarise",
                "what is this file",
                "explain this document",
                "tell me about this document",
                "analyze the attached file",
                "analyse the attached file",
                "explain its relevance",
                "attached file",
                "attached document",
                "analyze this file",
                "analyse this file",
                "review the attached",
                "extract the complete",
                "complete table",
                "full table",
                "extract the table",
                "extract table",
                "table from the attached",
                "table in the attached",
                "all rows",
                "all columns",
                "complete weekly",
                "key findings",
                "findings from this document",
                "findings in this document",
                "from this document",
                "in this document",
                "from the attached pdf",
                "from the attached document",
                "from the attached file",
                "key points from",
                "main points from",
            )
        )
        if summary_request:
            # A document-summary request needs broad coverage of the selected
            # attachment, not only the top few semantically similar chunks.
            ranked_hits = retrieve_all_file_chunks(
                user_id=str(user_id),
                eligible_file_ids=eligible_attachments,
                conversation_id=str(conversation_id),
            )
            vector_hits = []
            bm25_hits = []
        else:
            store = get_vector_store()
            vector_hits = retrieve_vector(
                store,
                query,
                str(user_id),
                str(conversation_id),
                eligible_attachments,
                k=candidate_k,
            )
            bm25_hits = retrieve_bm25(
                store,
                query,
                str(user_id),
                str(conversation_id),
                eligible_attachments,
                k=candidate_k,
            )
            hybrid_hits = retrieve_hybrid(vector_hits, bm25_hits, limit=candidate_k)
            ranked_hits = rerank_hits(query, hybrid_hits, limit=result_k)
        assembled = assemble_context(
            ranked_hits, max_chars=max_context_chars * (2 if summary_request else 1)
        )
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
            "retrieval_scope": "attachment",
            "workspace_file_count": len(
                eligible_file_ids(db, user_id, conversation_id, scope="workspace")
            ),
            "conversation_file_count": len(
                eligible_file_ids(
                    db,
                    user_id,
                    conversation_id,
                    scope="conversation",
                    ticket_id=ticket_id,
                )
            ),
            "attachment_file_ids": eligible_attachments,
            "summary_mode": summary_request,
            "retrieval_diagnostics": {
                "attachment": {
                    "mode": "all_selected_file_chunks"
                    if summary_request
                    else "hybrid_top_k",
                    "eligible_file_count": len(eligible_attachments),
                    "vector_hit_count": len(vector_hits),
                    "bm25_hit_count": len(bm25_hits),
                    "reranked_hit_count": len(ranked_hits),
                }
            },
        }

    lowered_query = query.lower()
    summary_request = any(
        phrase in lowered_query
        for phrase in (
            "summarize my uploaded documents",
            "summarise my uploaded documents",
            "summarize uploaded documents",
            "summarise uploaded documents",
            "summarize my documents",
            "summarise my documents",
            "summarize all documents",
            "summarise all documents",
            "summarize the documents",
            "summarise the documents",
            "key points",
            "across my documents",
            "across all documents",
        )
    )

    store_holder = {"store": None}
    search_diagnostics: dict[str, dict[str, int]] = {}
    # Resolve workspace eligibility once and reuse it for summary and semantic
    # retrieval. This avoids duplicate database queries and keeps the normal
    # retrieval path's eligibility checks deterministic.
    workspace_files = eligible_file_ids(db, user_id, conversation_id, scope="workspace")

    def search_scope(scope: str, scoped_conversation_id: str) -> tuple[list, list[str]]:
        files = (
            workspace_files
            if scope == "workspace"
            else eligible_file_ids(
                db, user_id, conversation_id, scope=scope, ticket_id=ticket_id
            )
        )
        if not files:
            search_diagnostics[scope] = {
                "eligible_file_count": 0,
                "vector_hit_count": 0,
                "bm25_hit_count": 0,
                "hybrid_hit_count": 0,
            }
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
        ranked_hits = rerank_hits(query, hybrid_hits, limit=result_k)
        search_diagnostics[scope] = {
            "eligible_file_count": len(files),
            "vector_hit_count": len(vector_hits),
            "bm25_hit_count": len(bm25_hits),
            "hybrid_hit_count": len(hybrid_hits),
            "reranked_hit_count": len(ranked_hits),
            "vector_candidates": _hit_diagnostics(vector_hits),
            "bm25_candidates": _hit_diagnostics(bm25_hits),
            "hybrid_candidates": _hit_diagnostics(hybrid_hits),
            "reranked_candidates": _hit_diagnostics(ranked_hits),
        }
        return ranked_hits, files

    if summary_request and workspace_files:
        # Summaries need broad document coverage, not only the six chunks most
        # similar to the word "summarize". Read indexed chunks for each eligible
        # workspace file; this also lets diagnostics distinguish missing lexical
        # index data from a semantic search miss.
        summary_hits = retrieve_all_file_chunks(
            user_id=str(user_id),
            eligible_file_ids=workspace_files,
            conversation_id="__workspace__",
        )
        summary_index_source = "bm25_index"
        # If the lexical index is absent or stale, inspect Chroma directly. This
        # both recovers valid indexed documents and distinguishes an index-sync
        # problem from an ingestion/eligibility problem in the diagnostics.
        if not summary_hits:
            if store_holder["store"] is None:
                store_holder["store"] = get_vector_store()
            stored = store_holder["store"].get(
                where={
                    "$and": [
                        {"user_id": str(user_id)},
                        {"conversation_id": "__workspace__"},
                        {"file_id": {"$in": workspace_files}},
                    ]
                },
                include=["documents", "metadatas"],
            )
            ids = stored.get("ids", [])
            contents = stored.get("documents", [])
            metadatas = stored.get("metadatas", [])
            eligible_set = set(workspace_files)
            for index, chunk_id in enumerate(ids):
                metadata = (metadatas[index] or {}) if index < len(metadatas) else {}
                file_id = str(metadata.get("file_id", ""))
                content = contents[index] if index < len(contents) else None
                if (
                    str(metadata.get("user_id")) != str(user_id)
                    or str(metadata.get("conversation_id")) != "__workspace__"
                    or file_id not in eligible_set
                    or not content
                ):
                    continue
                summary_hits.append(
                    RetrievalHit(
                        document=Document(page_content=content, metadata=metadata),
                        score=1.0,
                        source_method="chroma_index_scan",
                        rank=len(summary_hits) + 1,
                        debug={"chunk_id": chunk_id},
                    )
                )
            summary_hits.sort(
                key=lambda hit: (
                    str(hit.document.metadata.get("file_id", "")),
                    int(hit.document.metadata.get("chunk_index", 0) or 0),
                )
            )
            summary_index_source = "chroma_index_scan"
        if summary_hits:
            assembled = assemble_context(summary_hits, max_chars=max_context_chars * 2)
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
                    for hit in summary_hits
                ],
                "context": assembled["context"],
                "sources": assembled["sources"],
                "retrieval": ["indexed_document_chunks"],
                "retrieval_scope": "workspace",
                "workspace_file_count": len(workspace_files),
                "conversation_file_count": len(
                    eligible_file_ids(
                        db, user_id, conversation_id, scope="conversation"
                    )
                ),
                "summary_mode": True,
                "summary_chunk_count": len(summary_hits),
                "summary_index_source": summary_index_source,
                "summary_file_count": len(
                    {str(hit.document.metadata.get("file_id")) for hit in summary_hits}
                ),
                "retrieval_diagnostics": {
                    "workspace": {
                        "eligible_file_count": len(workspace_files),
                        "indexed_chunk_count": len(summary_hits),
                        "index_source": summary_index_source,
                    }
                },
            }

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
            "summary_mode": summary_request,
            "summary_indexed_chunk_count": 0 if summary_request else None,
            "retrieval_diagnostics": search_diagnostics,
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
        "summary_mode": summary_request,
        "retrieval_diagnostics": search_diagnostics,
    }


def find_named_document_files(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    ticket_id: uuid.UUID,
    name_terms: list[str],
) -> dict[str, list[str]]:
    """Find active indexed documents explicitly named by the operator.

    Results are restricted to the user's workspace or the current ticket
    conversation. No cross-user or cross-ticket document can be selected.
    """
    if not name_terms:
        return {"workspace": [], "conversation": [], "pending": []}

    from sqlalchemy import or_

    name_filters = [
        FileRecord.original_filename.ilike(f"%{term}%")
        for term in name_terms
        if term.strip()
    ]
    if not name_filters:
        return {"workspace": [], "conversation": [], "pending": []}

    rows = db.scalars(
        select(FileRecord).where(
            FileRecord.user_id == user_id,
            FileRecord.deletion_status == "active",
            or_(*name_filters),
            or_(
                (
                    FileRecord.conversation_id.is_(None)
                    & FileRecord.ticket_conversation_id.is_(None)
                    & (FileRecord.file_role == "workspace_document")
                ),
                (
                    (FileRecord.ticket_id == ticket_id)
                    & (FileRecord.ticket_conversation_id == conversation_id)
                    & FileRecord.conversation_id.is_(None)
                ),
            ),
        )
    ).all()

    result = {"workspace": [], "conversation": [], "pending": []}
    for row in rows:
        scope = (
            "workspace"
            if row.conversation_id is None and row.ticket_conversation_id is None
            else "conversation"
        )
        if row.ingestion_status == "completed":
            result[scope].append(str(row.id))
        else:
            result["pending"].append(str(row.id))
    return result


def retrieve_workspace(
    db: Session,
    user_id: uuid.UUID,
    query: str,
    *,
    candidate_k: int = 16,
    result_k: int = 8,
    max_context_chars: int = 12000,
    preferred_file_ids: list[uuid.UUID | str] | None = None,
) -> dict:
    """Retrieve active, indexed workspace documents without requiring a chat."""
    if not query or not query.strip():
        raise ValueError("Query must not be empty")
    if candidate_k < 1 or result_k < 1:
        raise ValueError("Retrieval limits must be positive")

    file_ids = eligible_file_ids(db, user_id, uuid.UUID(int=0), scope="workspace")
    if preferred_file_ids:
        preferred = {str(value) for value in preferred_file_ids}
        file_ids = [file_id for file_id in file_ids if file_id in preferred]
    if not file_ids:
        return {
            "query": query,
            "results": [],
            "context": "",
            "sources": [],
            "retrieval": ["vector", "bm25", "rrf", "reranking"],
            "retrieval_scope": "workspace",
            "workspace_file_count": 0,
            "summary_mode": False,
            "retrieval_diagnostics": {
                "workspace": {
                    "eligible_file_count": 0,
                    "vector_hit_count": 0,
                    "bm25_hit_count": 0,
                    "hybrid_hit_count": 0,
                }
            },
        }

    store = get_vector_store()
    vector_hits = retrieve_vector(
        store, query, str(user_id), "__workspace__", file_ids, k=candidate_k
    )
    bm25_hits = retrieve_bm25(
        store, query, str(user_id), "__workspace__", file_ids, k=candidate_k
    )
    hybrid_hits = retrieve_hybrid(vector_hits, bm25_hits, limit=candidate_k)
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
        "retrieval_scope": "workspace",
        "workspace_file_count": len(file_ids),
        "summary_mode": False,
        "retrieval_diagnostics": {
            "workspace": {
                "eligible_file_count": len(file_ids),
                "vector_hit_count": len(vector_hits),
                "bm25_hit_count": len(bm25_hits),
                "hybrid_hit_count": len(hybrid_hits),
                "reranked_hit_count": len(ranked_hits),
                "vector_candidates": _hit_diagnostics(vector_hits),
                "bm25_candidates": _hit_diagnostics(bm25_hits),
                "hybrid_candidates": _hit_diagnostics(hybrid_hits),
                "reranked_candidates": _hit_diagnostics(ranked_hits),
            }
        },
    }
