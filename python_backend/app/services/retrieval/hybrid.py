from __future__ import annotations

from app.services.retrieval.base import RetrievalHit


def reciprocal_rank_fusion(
    ranked_lists: list[list[RetrievalHit]],
    *,
    rrf_k: int = 60,
    limit: int = 8,
) -> list[RetrievalHit]:
    """Merge ranked lists by document identity using Reciprocal Rank Fusion."""
    if rrf_k < 1 or limit < 1:
        return []

    merged: dict[tuple[str, str, str], RetrievalHit] = {}
    fused_scores: dict[tuple[str, str, str], float] = {}

    for hits in ranked_lists:
        for position, hit in enumerate(hits, start=1):
            metadata = hit.document.metadata or {}
            identity = (
                str(metadata.get("file_id", "")),
                str(metadata.get("chunk_index", "")),
                hit.document.page_content,
            )
            if identity not in merged:
                merged[identity] = RetrievalHit(
                    document=hit.document,
                    score=0.0,
                    source_method="hybrid",
                    debug={"sources": []},
                )
                fused_scores[identity] = 0.0

            fused_scores[identity] += 1.0 / (rrf_k + position)
            sources = merged[identity].debug["sources"]
            if hit.source_method not in sources:
                sources.append(hit.source_method)

    ordered = sorted(fused_scores, key=fused_scores.get, reverse=True)[:limit]
    results = []
    for rank, identity in enumerate(ordered, start=1):
        hit = merged[identity]
        hit.score = fused_scores[identity]
        hit.rank = rank
        results.append(hit)
    return results


def retrieve_hybrid(vector_hits, bm25_hits, *, limit: int = 8, rrf_k: int = 60):
    return reciprocal_rank_fusion(
        [vector_hits, bm25_hits],
        rrf_k=rrf_k,
        limit=limit,
    )
