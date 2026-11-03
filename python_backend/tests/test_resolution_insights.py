from app.services.resolution_insights import build_resolution_insights, public_resolution


def test_resolution_insights_are_versioned_and_analytics_are_stable():
    result = build_resolution_insights(
        ticket={"id": "t1", "subject": "Refund status", "category": "billing", "priority": "normal"},
        triage={"category": "billing", "priority": "normal", "signals": ["refund"], "missing_information": ["transaction_reference"]},
        resolution={
            "draft_status": "generated",
            "recommended_action": "Verify refund status",
            "review_status": "pending_human_review",
            "requires_human_review": True,
            "evidence": [{"source": "Refund Policy", "citation": "Section 2", "content": "UPI refunds take 1–2 business days."}],
        },
        execution_trace=[{"node": "retrieve_knowledge", "node_elapsed_ms": 120.5}],
        response_evaluation={"passed": True, "issues": []},
    )
    assert result["schema_version"] == "1.0"
    assert result["issue"]["category"] == "billing"
    assert result["knowledge_sources"][0]["source"] == "Refund Policy"
    assert result["analytics"]["policy_references"] == ["Section 2"]
    assert result["analytics"]["processing_duration_ms"] == 120.5
    assert result["verification_requirements"] == ["Confirm: transaction_reference"]


def test_public_resolution_excludes_internal_trace_and_provider_details():
    result = public_resolution({
        "draft_response": "Hello",
        "review_status": "pending_human_review",
        "execution_trace": [{"provider_error_type": "AuthenticationError", "prompt_fingerprints": []}],
        "tool_result": {"raw": "private"},
        "draft_error": "AuthenticationError",
    })
    assert result == {"draft_response": "Hello", "review_status": "pending_human_review"}
