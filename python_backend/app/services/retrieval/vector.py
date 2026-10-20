from __future__ import annotations

from langchain_chroma import Chroma

from app.services.retrieval.base import RetrievalHit, normalize_filter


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

    results = store.similarity_search_with_relevance_scores(
        query,
        k=k,
        filter=normalize_filter(
            user_id,
            conversation_id,
            eligible_file_ids,
        ),
    )

    hits = []

    for rank, (document, score) in enumerate(results, start=1):
        metadata = document.metadata or {}

        if str(metadata.get("user_id")) != user_id:
            continue

        if str(metadata.get("conversation_id")) != conversation_id:
            continue

        if str(metadata.get("file_id")) not in eligible_ids:
            continue

        hits.append(
            RetrievalHit(
                document=document,
                score=float(score),
                source_method="vector",
                rank=rank,
            )
        )

    return hits
