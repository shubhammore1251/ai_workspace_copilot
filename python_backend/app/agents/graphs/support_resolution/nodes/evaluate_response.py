from __future__ import annotations
from typing import Any
from app.agents.graphs.support_resolution.services.response_evaluator import (
    evaluate_customer_response,
)
from app.services.customer_response_quality import safe_customer_response_fallback


def run(state: dict[str, Any]) -> dict[str, Any]:
    """Evaluate safety/completeness, fall back on deterministic failure, then apply review gate."""
    from app.agents.graphs.support_resolution.evaluators.review_gate import (
        apply_human_review_gate,
    )

    response = str(state.get("draft_response") or "")
    ticket = state.get("ticket") or {}
    evaluation = evaluate_customer_response(
        response,
        customer_message=f"{ticket.get('subject', '')}\n{ticket.get('body', '')}",
        evidence=state.get("evidence") or [],
        max_characters=int(state.get("draft_max_characters") or 1200),
    )
    updates: dict[str, Any] = {"response_evaluation": evaluation}
    trace = [
        {
            "node": "evaluate_response",
            "status": "passed" if evaluation["passed"] else "failed",
            "issues": evaluation["issues"],
            "checks": evaluation["checks"],
        }
    ]
    if not evaluation["passed"] and response:
        context = state.get("prepared_context") or {}
        fallback = safe_customer_response_fallback(
            context, company_name=str(context.get("company_name") or "Support")
        )
        updates.update(
            {
                "draft_response": fallback,
                "draft_status": "safe_fallback",
                "draft_error": state.get("draft_error") or "response_evaluation_failed",
            }
        )
        evaluated_state = {**state, **updates}
        fallback_evaluation = evaluate_customer_response(
            fallback,
            customer_message=f"{ticket.get('subject', '')}\n{ticket.get('body', '')}",
            evidence=state.get("evidence") or [],
            max_characters=int(state.get("draft_max_characters") or 1200),
        )
        updates["response_evaluation"] = fallback_evaluation
        trace.append(
            {
                "node": "response_fallback",
                "status": "completed",
                "evaluation_passed": fallback_evaluation["passed"],
            }
        )
        evaluated_state = {**state, **updates}
    else:
        evaluated_state = {**state, **updates}
    gate = apply_human_review_gate(evaluated_state)
    return {
        **updates,
        **gate,
        "execution_trace": [*trace, *gate.get("execution_trace", [])],
    }
