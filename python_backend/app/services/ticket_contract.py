from __future__ import annotations

from typing import Any

from app.services.ticket_ingestion import classify_ticket

VALID_PRIORITIES = {"normal", "high", "urgent"}


def normalize_ticket_fields(
    *,
    subject: str,
    body: str,
    category: str | None = None,
    priority: str | None = None,
) -> dict[str, Any]:
    """Normalize source-independent fields before any ticket is persisted."""
    normalized_subject = " ".join((subject or "").split())
    normalized_body = (body or "").strip()
    triage = classify_ticket(normalized_subject, normalized_body)

    normalized_category = (category or "").strip()[:50] or triage["category"]
    normalized_priority = (priority or "").strip().lower()
    if normalized_priority not in VALID_PRIORITIES:
        normalized_priority = triage["priority"]

    return {
        "subject": normalized_subject[:300],
        "body": normalized_body[:20000],
        "category": normalized_category,
        "priority": normalized_priority,
        "triage": triage,
    }
