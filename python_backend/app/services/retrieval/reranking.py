from __future__ import annotations

import re

from app.services.retrieval.base import RetrievalHit

_WORD_RE = re.compile(r"[a-z0-9_+#.-]+", re.IGNORECASE)


def rerank_hits(query: str, hits: list[RetrievalHit], *, limit: int = 6) -> list[RetrievalHit]:
    """Deterministic lightweight reranker; replaceable with a cross-encoder later.

    Combines the incoming retrieval score with query-term coverage and exact
    phrase evidence. It makes no external API calls and is deterministic in tests.
    """
    if limit <= 0 or not query.strip():
        return []

    query_terms = set(token.lower() for token in _WORD_RE.findall(query))
    phrase = " ".join(query.lower().split())
    rescored = []
    for original_rank, hit in enumerate(hits, start=1):
        metadata = hit.document.metadata or {}
        content = hit.document.page_content.lower()
        # Paths are strong evidence for repository questions (e.g. route, service,
        # schema, tests). Score them separately so matching filenames can surface.
        path_text = " ".join(str(metadata.get(key, "")) for key in ("path", "filename", "source")).lower()
        searchable_text = f"{path_text} {content}"
        content_terms = set(token.lower() for token in _WORD_RE.findall(searchable_text))
        path_terms = set(token.lower() for token in _WORD_RE.findall(path_text))
        coverage = len(query_terms & content_terms) / max(1, len(query_terms))
        phrase_bonus = 0.25 if phrase and phrase in searchable_text else 0.0
        path_coverage = len(query_terms & path_terms) / max(1, len(query_terms))
        # Rank-based component keeps score scales from different retrievers comparable.
        rank = hit.rank or original_rank
        rank_score = 1.0 / (60 + rank)
        score = (0.55 * coverage) + (0.25 * path_coverage) + phrase_bonus + (0.20 * rank_score)
        rescored.append((score, original_rank, hit))

    rescored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
    output = []
    for rank, (score, _, hit) in enumerate(rescored[:limit], start=1):
        output.append(
            RetrievalHit(
                document=hit.document,
                score=float(score),
                source_method="reranked",
                rank=rank,
                debug={**hit.debug, "prior_method": hit.source_method},
            )
        )
    return output
