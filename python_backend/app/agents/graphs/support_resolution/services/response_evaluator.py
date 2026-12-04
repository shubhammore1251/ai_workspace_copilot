from __future__ import annotations

from typing import Any

from app.services.customer_response_quality import customer_response_quality_issues


def evaluate_customer_response(
    response: str,
    *,
    customer_message: str,
    evidence: list[dict[str, Any]],
    max_characters: int = 1200,
) -> dict[str, Any]:
    """Run deterministic safety/completeness checks; do not claim semantic fact verification."""
    issues = customer_response_quality_issues(
        response,
        max_characters=max_characters,
        customer_message=customer_message,
        knowledge_evidence=evidence,
    )
    return {
        "passed": not issues,
        "issues": issues,
        "checks": {
            "non_empty_and_length": bool(response and len(response) <= max_characters),
            "internal_policy_leakage": not any(
                "internal" in issue.lower() or "approval" in issue.lower()
                for issue in issues
            ),
            "question_completeness": not any(
                "answer both" in issue.lower() for issue in issues
            ),
            "evidence_available": bool(evidence),
        },
        "limitations": [
            "Deterministic checks do not prove every factual claim is entailed by evidence.",
            "Operational claims must be supported by a matching read-only tool record.",
        ],
    }
