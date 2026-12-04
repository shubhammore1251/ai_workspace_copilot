from __future__ import annotations

from typing import Any

INSIGHTS_SCHEMA_VERSION = "1.0"


def _strings(value: Any, limit: int = 8) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip()[:240] for item in value if str(item).strip()][:limit]


def build_resolution_insights(
    *,
    ticket: dict[str, Any],
    triage: dict[str, Any],
    resolution: dict[str, Any],
    execution_trace: list[dict[str, Any]],
    response_evaluation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a versioned, user-facing summary from persisted workflow evidence only."""
    evidence = (
        resolution.get("evidence")
        if isinstance(resolution.get("evidence"), list)
        else []
    )
    sources: list[dict[str, Any]] = []
    policy_references: list[str] = []
    for item in evidence[:8]:
        if not isinstance(item, dict):
            continue
        source = str(item.get("source") or "Knowledge source")[:160]
        citation = str(item.get("citation") or item.get("location") or "").strip()[:240]
        excerpt = str(item.get("content") or "").strip()[:500]
        if citation and citation not in policy_references:
            policy_references.append(citation)
        sources.append(
            {
                "source": source,
                "reference": citation or None,
                "excerpt": excerpt or None,
            }
        )

    missing = _strings(triage.get("missing_information"), 10)
    lookup = resolution.get("tool_result")
    verification: list[str] = []
    if missing:
        verification.extend(f"Confirm: {item}" for item in missing)
    if isinstance(lookup, dict):
        status = str(lookup.get("status") or "").lower()
        if status not in {"success", "completed", "found"}:
            verification.append(
                "Live operational status was not confirmed by a matching connected record."
            )
    if not evidence:
        verification.append(
            "Verify product or policy-specific claims against the current company knowledge base."
        )

    duration_ms = sum(
        float(event.get("node_elapsed_ms") or 0)
        for event in execution_trace
        if isinstance(event, dict)
    )
    evaluation = response_evaluation if isinstance(response_evaluation, dict) else {}
    passed = (
        evaluation.get("passed") if isinstance(evaluation.get("passed"), bool) else None
    )
    raw_issues = _strings(evaluation.get("issues"), 6)
    issue_categories = []
    for issue in raw_issues:
        normalized = issue.lower()
        category = (
            "incomplete_answer"
            if any(
                term in normalized
                for term in ("question", "answer", "complete", "missing")
            )
            else "unsupported_claim"
            if any(term in normalized for term in ("evidence", "unsupported", "claim"))
            else "length_or_format"
            if any(term in normalized for term in ("character", "length", "format"))
            else "response_quality"
        )
        if category not in issue_categories:
            issue_categories.append(category)
    return {
        "schema_version": INSIGHTS_SCHEMA_VERSION,
        "issue": {
            "summary": str(ticket.get("subject") or "Customer support request")[:300],
            "category": str(
                triage.get("category") or ticket.get("category") or "uncategorized"
            )[:80],
            "priority": str(
                triage.get("priority") or ticket.get("priority") or "normal"
            )[:40],
            "signals": _strings(triage.get("signals"), 8),
        },
        "policy": {
            "references": policy_references,
            "evidence_available": bool(sources),
        },
        "knowledge_sources": sources,
        "recommended_next_action": str(
            resolution.get("recommended_action")
            or triage.get("recommended_action")
            or "Review the ticket and draft."
        )[:300],
        "verification_requirements": list(dict.fromkeys(verification)),
        "draft": {
            "status": str(resolution.get("draft_status") or "not_generated"),
            "quality_passed": passed,
            "quality_issue_categories": issue_categories,
            "review_status": str(
                resolution.get("review_status") or "pending_human_review"
            ),
            "human_review_required": bool(
                resolution.get("requires_human_review", True)
            ),
        },
        "analytics": {
            "issue_category": str(
                triage.get("category") or ticket.get("category") or "uncategorized"
            )[:80],
            "policy_references": policy_references,
            "resolution_outcome": str(
                resolution.get("review_status") or "pending_human_review"
            ),
            "evidence_count": len(sources),
            "evidence_coverage": "available" if sources else "missing",
            "processing_duration_ms": round(duration_ms, 2),
        },
    }


PUBLIC_RESOLUTION_KEYS = {
    "ticket_id",
    "draft_response",
    "draft_status",
    "recommended_action",
    "action_reason",
    "review_status",
    "requires_human_review",
    "auto_send_eligible",
    "external_action_executed",
    "safety_note",
    "evidence_note",
    "citations",
    "resolution_insights",
    "execution_status",
    "execution_error",
    "email_send_status",
    "email_send_mode",
    "email_send_attempted_at",
    "email_sent_at",
    "email_send_error",
    "email_send_retryable",
    "review_decision",
    "rejected_drafts",
    "active_workflow_run_id",
    "generated_at",
}


def public_resolution(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    return {key: item for key, item in value.items() if key in PUBLIC_RESOLUTION_KEYS}
