from __future__ import annotations

from app.services.retrieval.base import RetrievalHit, normalize_filter
from app.services.retrieval.qdrant_store import to_qdrant_filter


def retrieve_vector(
    store,
    query: str,
    user_id: str,
    conversation_id: str,
    eligible_file_ids: list[str],
    k: int = 8,
) -> list[RetrievalHit]:
    if not query.strip() or k <= 0 or not eligible_file_ids:
        return []

    eligible_ids = set(eligible_file_ids)

    # Qdrant cosine scores are similarities (higher is better), not distances.
    results = store.similarity_search_with_score(
        query,
        k=k,
        filter=to_qdrant_filter(
            normalize_filter(user_id, conversation_id, eligible_file_ids)
        ),
    )

    hits = []

    for rank, (document, similarity) in enumerate(results, start=1):
        metadata = document.metadata or {}

        if str(metadata.get("user_id")) != user_id:
            continue

        if str(metadata.get("conversation_id")) not in {"__workspace__", conversation_id}:
            continue

        if str(metadata.get("file_id")) not in eligible_ids:
            continue

        hits.append(
            RetrievalHit(
                document=document,
                score=max(0.0, min(1.0, float(similarity))),
                source_method="vector",
                rank=rank,
            )
        )

    return hits
