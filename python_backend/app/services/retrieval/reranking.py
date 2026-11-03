
from __future__ import annotations

import re

from app.services.retrieval.base import RetrievalHit
from app.services.retrieval.evidence_selection import select_document_hits

_WORD_RE = re.compile(r"[a-z0-9_+#.-]+", re.IGNORECASE)


def rerank_hits(
    query: str,
    hits: list[RetrievalHit],
    *,
    limit: int = 6,
) -> list[RetrievalHit]:
    """Rank hybrid retrieval candidates, then discard weakly related chunks."""
    if limit <= 0 or not query.strip():
        return []

    query_terms = {
        token.lower()
        for token in _WORD_RE.findall(query)
    }
    phrase = " ".join(query.lower().split())
    rescored = []

    for original_rank, hit in enumerate(hits, start=1):
        metadata = hit.document.metadata or {}
        content = hit.document.page_content.lower()
        path_text = " ".join(
            str(metadata.get(key, ""))
            for key in ("path", "filename", "source")
        ).lower()
        searchable_text = f"{path_text} {content}"
        content_terms = {
            token.lower()
            for token in _WORD_RE.findall(searchable_text)
        }
        path_terms = {
            token.lower()
            for token in _WORD_RE.findall(path_text)
        }

        coverage = len(query_terms & content_terms) / max(1, len(query_terms))
        phrase_bonus = 0.25 if phrase and phrase in searchable_text else 0.0
        path_coverage = len(query_terms & path_terms) / max(1, len(query_terms))

        rank = hit.rank or original_rank
        rank_score = 1.0 / (60 + rank)
        score_components = {
            "term_coverage": round(coverage, 6),
            "path_coverage": round(path_coverage, 6),
            "phrase_bonus": round(phrase_bonus, 6),
            "rrf_rank_score": round(rank_score, 6),
        }
        score = (
            (0.55 * coverage)
            + (0.25 * path_coverage)
            + phrase_bonus
            + (0.20 * rank_score)
        )
        rescored.append((score, original_rank, hit, score_components))

    rescored.sort(key=lambda item: (item[0], -item[1]), reverse=True)

    reranked: list[RetrievalHit] = []
    for rank, (score, original_rank, hit, score_components) in enumerate(rescored, start=1):
        reranked.append(
            RetrievalHit(
                document=hit.document,
                score=float(score),
                source_method="reranked",
                rank=rank,
                debug={
                    **hit.debug,
                    "prior_method": hit.source_method,
                    "prior_rank": hit.rank or original_rank,
                    "rerank_score_components": score_components,
                },
            )
        )

    # Apply the shared relevance gate after ranking, preserving each hit's
    # document metadata and ranking score.
    return select_document_hits(query, reranked, limit=limit)
