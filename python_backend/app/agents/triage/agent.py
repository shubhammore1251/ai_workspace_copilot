from __future__ import annotations

from typing import Any

from app.services.ticket_ingestion import classify_ticket


TRIAGE_FIELDS = {
    "category",
    "priority",
    "routing_recommendation",
    "missing_information",
    "recommended_action",
    "confidence",
    "signals",
    "requires_human_review",
}


def run_triage_agent(
    subject: str,
    body: str,
    existing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a normalized, deterministic ticket triage result.

    The shared classifier provides explainable rules for urgency, category,
    missing information, and routing. Existing persisted triage values are
    retained when present so rerunning resolution does not silently overwrite
    a reviewed decision.
    """
    computed = classify_ticket(subject, body)
    existing_values = existing or {}
    triage = {
        **computed,
        **{
            key: value
            for key, value in existing_values.items()
            if key in TRIAGE_FIELDS and value is not None
        },
    }
    return {
        "triage": triage,
        "execution_trace": {
            "node": "triage_agent",
            "status": "completed",
            "category": triage["category"],
            "priority": triage["priority"],
            "recommended_action": triage["recommended_action"],
            "missing_information_count": len(triage.get("missing_information") or []),
            "human_review_required": bool(triage.get("requires_human_review", True)),
        },
    }
