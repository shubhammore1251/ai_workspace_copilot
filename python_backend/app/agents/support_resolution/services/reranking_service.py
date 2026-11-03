from __future__ import annotations

import hashlib
from typing import Any

from app.services.retrieval.base import RetrievalHit
from langchain_core.documents import Document


def merge_query_rankings(query_hits: list[RetrievalHit], *, limit: int = 8, rrf_k: int = 60) -> tuple[list[RetrievalHit], dict[str, Any]]:
    """Fuse already-ranked results from decomposed ticket queries using RRF.

    Each per-query result has already passed vector/BM25 fusion and the shared
    lexical reranker. This stage combines query variants only; it deliberately
    does not rerun the lexical reranker on an already-ranked result set.
    """
    if limit <= 0 or not query_hits:
        return [], {"input_count": len(query_hits), "output_count": 0, "method": "query_rrf"}
    query_indexes = {int((hit.debug or {}).get("query_index", 1) or 1) for hit in query_hits}
    if len(query_indexes) <= 1:
        selected = query_hits[:limit]
        return selected, {
            "input_count": len(query_hits),
            "unique_candidate_count": len({
                (hit.file_id, hit.chunk_id, hit.document.page_content) for hit in query_hits
            }),
            "output_count": len(selected),
            "method": "single_query_passthrough",
            "rrf_k": rrf_k,
        }
    grouped: dict[str, dict[str, Any]] = {}
    for position, hit in enumerate(query_hits, start=1):
        metadata = hit.document.metadata or {}
        identity_material = "|".join((
            str(metadata.get("file_id", "")),
            str(metadata.get("chunk_index", "")),
            hit.document.page_content or "",
        ))
        identity = hashlib.sha256(identity_material.encode("utf-8")).hexdigest()
        query_index = int((hit.debug or {}).get("query_index", 1) or 1)
        group = grouped.setdefault(identity, {"hit": hit, "score": 0.0, "queries": set(), "best_rank": position})
        group["score"] += 1.0 / (rrf_k + int(hit.rank or position))
        group["queries"].add(query_index)
        group["best_rank"] = min(group["best_rank"], int(hit.rank or position))
        if hit.score > group["hit"].score:
            group["hit"] = hit
    ordered = sorted(grouped.values(), key=lambda item: item["score"], reverse=True)[:limit]
    results: list[RetrievalHit] = []
    for rank, item in enumerate(ordered, start=1):
        original = item["hit"]
        results.append(RetrievalHit(
            document=Document(page_content=original.document.page_content, metadata=dict(original.document.metadata or {})),
            score=float(item["score"]),
            source_method="query_rrf",
            rank=rank,
            debug={**(original.debug or {}), "query_indexes": sorted(item["queries"]), "prior_method": original.source_method},
        ))
    return results, {
        "input_count": len(query_hits),
        "unique_candidate_count": len(grouped),
        "output_count": len(results),
        "method": "reciprocal_rank_fusion_across_ticket_queries",
        "rrf_k": rrf_k,
        "candidates": [
            {"file_id": hit.file_id, "chunk_id": hit.chunk_id, "rank": hit.rank,
             "score": round(hit.score, 8), "query_indexes": hit.debug.get("query_indexes", [])}
            for hit in results
        ],
    }
