from __future__ import annotations

import logging
from time import perf_counter
from typing import Any

from langchain_core.documents import Document
from sqlalchemy import select

from app.agents.graphs.support_resolution.state import ResolutionState
from app.models.file_record import FileRecord
from app.services.retrieval_service import (
    retrieve as retrieve_workspace_documents,
    retrieve_workspace,
)
from app.services.retrieval.base import RetrievalHit
from app.agents.graphs.support_resolution.services.context_builder import (
    build_knowledge_context,
)
from app.agents.graphs.support_resolution.services.reranking_service import (
    merge_query_rankings,
)

logger = logging.getLogger(__name__)


def _trace(node: str, status: str = "completed", **details: Any) -> dict[str, Any]:
    return {"node": node, "status": status, **details}


def retrieve_ticket_knowledge(state: ResolutionState) -> dict[str, Any]:
    """Prefer workspace policies; retain conversation attachments as a fallback."""
    db, user_id = state.get("db"), state.get("user_id")
    query = f"{state['ticket'].get('subject', '')}\n{state['ticket'].get('body', '')}"[
        :8000
    ].strip()
    if db is None or user_id is None:
        empty_context, context_diagnostics = build_knowledge_context(
            [], max_tokens=3500
        )
        return {
            "evidence": [],
            "knowledge_context": empty_context,
            "execution_trace": [
                _trace(
                    "knowledge_agent",
                    evidence_count=0,
                    reason="database_context_unavailable",
                ),
                _trace(
                    "build_knowledge_context", evidence_count=0, **context_diagnostics
                ),
            ],
        }

    candidates: list[RetrievalHit] = []
    errors: list[str] = []
    selected_scope = "workspace"
    retrieval_diagnostics: dict[str, Any] = {}
    query_fusion_diagnostics: dict[str, Any] = {}

    queries = list(state.get("retrieval_queries") or [query])[:3]
    try:
        for query_index, retrieval_query in enumerate(queries, start=1):
            query_started = perf_counter()
            workspace_result = retrieve_workspace(
                db,
                user_id,
                retrieval_query,
                candidate_k=16,
                result_k=8,
                max_context_chars=8000,
            )
            retrieval_diagnostics[f"workspace_query_{query_index}"] = {
                **(workspace_result.get("retrieval_diagnostics", {}) or {}),
                "elapsed_ms": round((perf_counter() - query_started) * 1000, 3),
            }
            for index, item in enumerate(workspace_result.get("results", []), start=1):
                metadata = dict(item.get("metadata") or {})
                file_id = str(metadata.get("file_id", ""))
                source = str(
                    metadata.get("filename")
                    or metadata.get("original_filename")
                    or file_id
                    or "Workspace document"
                )
                location_value = metadata.get("page")
                if location_value is not None:
                    citation_location = f"page {location_value}"
                elif metadata.get("sheet") is not None:
                    location_value = metadata["sheet"]
                    citation_location = f"sheet {location_value}"
                else:
                    location_value = (
                        metadata.get("source")
                        or f"chunk {metadata.get('chunk_index', index)}"
                    )
                    citation_location = str(location_value)
                metadata.update(
                    {
                        "file_id": file_id,
                        "source": source,
                        "conversation_id": "__workspace__",
                        "location": str(location_value),
                        "citation": f"[{source}, {citation_location}]",
                    }
                )
                candidates.append(
                    RetrievalHit(
                        document=Document(
                            page_content=str(item.get("content", ""))[:5000],
                            metadata=metadata,
                        ),
                        score=float(item.get("score") or 0.0),
                        source_method=str(item.get("retrieval_method", "hybrid")),
                        rank=int(item.get("rank") or index),
                        debug={"query_index": query_index},
                    )
                )
    except Exception as exc:
        logger.warning(
            "Workspace ticket knowledge retrieval failed: %s",
            type(exc).__name__,
            exc_info=True,
        )
        errors.append(type(exc).__name__)

    # In a live chat investigation, search that conversation's own attachments
    # as well as workspace documents. Background ticket workflows retain the
    # historical fallback across the user's conversations when workspace evidence
    # is unavailable.
    current_conversation_id = state.get("conversation_id")
    if current_conversation_id is not None or not candidates:
        selected_scope = "workspace_and_conversation" if candidates else "conversation"
        if current_conversation_id is not None:
            conversation_ids = [current_conversation_id]
        else:
            conversation_ids = db.scalars(
                select(FileRecord.conversation_id)
                .where(
                    FileRecord.user_id == user_id,
                    FileRecord.conversation_id.is_not(None),
                    FileRecord.ingestion_status == "completed",
                    FileRecord.deletion_status == "active",
                )
                .distinct()
                .limit(100)
            ).all()
        for conversation_id in conversation_ids:
            try:
                # Keep the attachment fallback to the original full ticket query;
                # workspace retrieval already benefits from the decomposed variants.
                for query_index, retrieval_query in enumerate(queries[:1], start=1):
                    query_started = perf_counter()
                    retrieved = retrieve_workspace_documents(
                        db,
                        user_id,
                        retrieval_query,
                        conversation_id,
                        candidate_k=8,
                        result_k=8,
                        max_context_chars=8000,
                    )
                    retrieval_diagnostics[
                        f"conversation:{conversation_id}:query_{query_index}"
                    ] = {
                        **(retrieved.get("retrieval_diagnostics", {}) or {}),
                        "elapsed_ms": round((perf_counter() - query_started) * 1000, 3),
                    }
                    for index, item in enumerate(retrieved.get("results", []), start=1):
                        metadata = dict(item.get("metadata") or {})
                        file_id = str(metadata.get("file_id", ""))
                        source = str(
                            metadata.get("filename")
                            or metadata.get("original_filename")
                            or file_id
                            or "Conversation attachment"
                        )
                        location_value = metadata.get("page")
                        if location_value is not None:
                            citation_location = f"page {location_value}"
                        elif metadata.get("sheet") is not None:
                            location_value = metadata["sheet"]
                            citation_location = f"sheet {location_value}"
                        else:
                            location_value = (
                                metadata.get("source")
                                or f"chunk {metadata.get('chunk_index', index)}"
                            )
                            citation_location = str(location_value)
                        metadata.update(
                            {
                                "file_id": file_id,
                                "source": source,
                                "conversation_id": str(conversation_id),
                                "location": str(location_value),
                                "citation": f"[{source}, {citation_location}]",
                            }
                        )
                        candidates.append(
                            RetrievalHit(
                                document=Document(
                                    page_content=str(item.get("content", ""))[:5000],
                                    metadata=metadata,
                                ),
                                score=float(item.get("score") or 0.0),
                                source_method=str(
                                    item.get("retrieval_method", "hybrid")
                                ),
                                rank=int(item.get("rank") or index),
                                debug={"query_index": query_index},
                            )
                        )
            except Exception as exc:
                logger.warning(
                    "Ticket conversation-attachment retrieval failed: %s",
                    type(exc).__name__,
                    exc_info=True,
                )
                errors.append(type(exc).__name__)

    # Per-query retrieval is already hybrid-fused and reranked. Fuse query variants
    # with RRF instead of applying the lexical reranker a second time.
    candidates, query_fusion_diagnostics = merge_query_rankings(candidates, limit=8)
    evidence = []
    for hit in candidates:
        metadata = hit.document.metadata or {}
        evidence.append(
            {
                "content": hit.document.page_content,
                "source": str(metadata.get("source") or "Workspace document"),
                "file_id": str(metadata.get("file_id", "")),
                "conversation_id": str(metadata.get("conversation_id", "")),
                "location": str(metadata.get("location", "")),
                "citation": str(
                    metadata.get("citation")
                    or f"[{metadata.get('source', 'Document')}]"
                ),
                "score": hit.score,
                "rank": hit.rank,
                "retrieval_method": hit.source_method,
            }
        )

    context, context_diagnostics = build_knowledge_context(evidence, max_tokens=3500)
    return {
        "evidence": evidence,
        "knowledge_context": context,
        "execution_trace": [
            _trace(
                "knowledge_agent",
                evidence_count=len(evidence),
                candidate_count=len(candidates),
                retrieval_errors=len(errors),
                retrieval_error_types=errors,
                retrieval_scope=selected_scope,
                retrieval_query_count=len(queries),
                retrieval_query_character_counts=[len(item) for item in queries],
                retrieval_methods=["vector", "bm25", "rrf", "reranking", "query_rrf"],
                retrieval_diagnostics=retrieval_diagnostics,
                query_fusion_diagnostics=query_fusion_diagnostics,
                evidence_manifest=[
                    {
                        "file_id": item["file_id"],
                        "source": item["source"],
                        "location": item["location"],
                        "rank": item["rank"],
                        "score": round(float(item["score"]), 8),
                        "retrieval_method": item["retrieval_method"],
                        "content_characters": len(item["content"]),
                    }
                    for item in evidence
                ],
            ),
            _trace(
                "build_knowledge_context",
                evidence_count=len(evidence),
                **context_diagnostics,
            ),
        ],
    }
