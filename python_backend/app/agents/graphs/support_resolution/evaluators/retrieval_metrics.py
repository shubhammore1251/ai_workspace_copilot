from __future__ import annotations

import math
from typing import Iterable


def evaluate_retrieval(
    retrieved_ids: Iterable[str],
    relevant_ids: Iterable[str],
    *,
    k: int = 5,
) -> dict[str, float | int | None]:
    """Calculate Recall@K, Precision@K, MRR and nDCG@K for labeled retrieval runs."""
    if k < 1:
        raise ValueError("k must be positive")
    retrieved = [str(item) for item in retrieved_ids][:k]
    relevant = {str(item) for item in relevant_ids}
    if not relevant:
        return {
            "k": k,
            "retrieved_count": len(retrieved),
            "relevant_count": 0,
            "recall_at_k": None,
            "precision_at_k": None,
            "mrr": 0.0,
            "ndcg_at_k": None,
        }
    hits = [1 if item in relevant else 0 for item in retrieved]
    hit_count = sum(hits)
    first_rank = next((index for index, hit in enumerate(hits, start=1) if hit), None)
    dcg = sum(hit / math.log2(index + 1) for index, hit in enumerate(hits, start=1))
    ideal_hits = min(len(relevant), k)
    idcg = sum(1 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
    return {
        "k": k,
        "retrieved_count": len(retrieved),
        "relevant_count": len(relevant),
        "recall_at_k": hit_count / len(relevant),
        "precision_at_k": hit_count / k,
        "mrr": 1.0 / first_rank if first_rank else 0.0,
        "ndcg_at_k": dcg / idcg if idcg else 0.0,
    }
