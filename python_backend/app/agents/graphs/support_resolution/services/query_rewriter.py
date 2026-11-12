from __future__ import annotations

import re
from typing import Any

_WORDS = re.compile(r"[a-z0-9][a-z0-9_+#.-]{1,}", re.IGNORECASE)
_STOP = {
    "about", "after", "again", "also", "been", "being", "could", "does", "from",
    "have", "help", "here", "into", "just", "like", "need", "please", "same",
    "that", "their", "there", "these", "they", "this", "want", "were", "what",
    "when", "where", "which", "with", "would", "your", "customer", "issue",
}


def build_ticket_queries(ticket: dict[str, Any], *, max_queries: int = 3) -> list[str]:
    """Create bounded deterministic retrieval queries without changing ticket meaning.

    The original query is retained first. Subject and body variants improve recall when
    long customer messages dilute the core issue. This is query decomposition, not an
    LLM-generated interpretation, so it cannot invent identifiers or policy claims.
    """
    subject = str(ticket.get("subject") or "").strip()
    body = str(ticket.get("body") or "").strip()
    original = f"{subject}\n{body}".strip()[:8000]
    if not original:
        return []
    queries: list[str] = [original]
    if subject and subject.lower() != body.lower():
        queries.append(subject[:500])
    if body:
        terms = [
            token.lower() for token in _WORDS.findall(body)
            if token.lower() not in _STOP and not token.isdigit()
        ]
        unique: list[str] = []
        for token in terms:
            if token not in unique:
                unique.append(token)
            if len(unique) >= 12:
                break
        focused = " ".join(unique)
        if focused and focused.lower() not in {q.lower() for q in queries}:
            queries.append(focused[:500])
    result: list[str] = []
    seen: set[str] = set()
    for query in queries:
        normalized = " ".join(query.lower().split())
        if normalized and normalized not in seen:
            result.append(query)
            seen.add(normalized)
        if len(result) >= max(1, max_queries):
            break
    return result
