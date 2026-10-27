
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9+#.-]+", re.IGNORECASE)

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by",
    "can", "could", "did", "do", "does", "for", "from", "had", "has",
    "have", "how", "i", "in", "into", "is", "it", "its", "may", "might",
    "of", "on", "or", "our", "please", "should", "tell", "that", "the",
    "their", "them", "there", "these", "this", "those", "to", "was",
    "were", "what", "when", "where", "which", "who", "why", "will",
    "with", "would", "you", "your",
}


def query_terms(text: str) -> set[str]:
    """Return informative normalized terms from a query or evidence text."""
    return {
        token.lower()
        for token in _TOKEN_RE.findall(text or "")
        if len(token) > 1 and token.lower() not in _STOP_WORDS
    }


def _overlap_score(query: str, text: str) -> float:
    terms = query_terms(query)
    if not terms:
        return 1.0

    candidate_terms = query_terms(text)
    if not candidate_terms:
        return 0.0

    return len(terms & candidate_terms) / len(terms)


def _contains_quoted_phrase(query: str, text: str) -> bool:
    phrases = re.findall(r'"([^"]{2,})"', query or "")
    normalized = " ".join((text or "").lower().split())
    return any(" ".join(phrase.lower().split()) in normalized for phrase in phrases)


def is_relevant(
    query: str,
    text: str,
    *,
    min_overlap: float = 0.15,
) -> bool:
    """Conservative lexical relevance gate; not a factuality check."""
    if not query.strip() or not text.strip():
        return False

    terms = query_terms(query)
    if not terms:
        return True

    if _contains_quoted_phrase(query, text):
        return True

    overlap = _overlap_score(query, text)

    # Short queries have fewer terms and require a direct match.
    if len(terms) <= 2:
        return overlap >= 0.5

    return overlap >= min_overlap


def select_web_results(
    query: str,
    results: Sequence[Mapping[str, Any]],
    *,
    limit: int = 5,
) -> list[dict[str, str]]:
    """Filter and deduplicate web results while preserving citation metadata."""
    if limit <= 0:
        return []

    selected: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for result in results:
        title = str(result.get("title") or "Untitled result")[:300]
        url = str(result.get("url") or "")[:2000]
        content = str(result.get("content") or "")[:5000]

        if not url.startswith(("https://", "http://")):
            continue

        normalized_url = url.rstrip("/").lower()
        if normalized_url in seen_urls:
            continue

        searchable = f"{title}\n{content}"
        if not is_relevant(query, searchable):
            continue

        seen_urls.add(normalized_url)
        selected.append(
            {
                "title": title,
                "url": url,
                "content": content,
            }
        )

        if len(selected) >= limit:
            break

    return selected


def select_document_hits(
    query: str,
    hits: Sequence[Any],
    *,
    limit: int = 6,
) -> list[Any]:
    """Remove weakly related chunks without changing their metadata or scores."""
    if limit <= 0:
        return []

    selected: list[Any] = []

    for hit in hits:
        document = getattr(hit, "document", None)
        if document is None:
            continue

        metadata = getattr(document, "metadata", None) or {}
        searchable = "\n".join(
            [
                str(metadata.get("filename") or ""),
                str(metadata.get("path") or ""),
                str(metadata.get("source") or ""),
                str(getattr(document, "page_content", "") or ""),
            ]
        )

        if is_relevant(query, searchable):
            selected.append(hit)

        if len(selected) >= limit:
            break

    return selected
