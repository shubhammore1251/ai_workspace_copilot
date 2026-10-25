from types import SimpleNamespace


def _ticket(priority="normal", category="bug"):
    return SimpleNamespace(
        id="ticket-123",
        subject="Application crashes",
        body="The application crashes when I save a record.",
        customer_email="customer@example.com",
        source="portal",
        priority=priority,
        category=category,
    )


def test_urgent_ticket_is_escalated_without_llm(monkeypatch):
    from app.agents.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")

    def unexpected_llm(*args, **kwargs):
        raise AssertionError("Urgent ticket must not need a model call")

    monkeypatch.setattr("langchain_openai.ChatOpenAI", unexpected_llm)
    result = graph.run_support_resolution(
        ticket=_ticket(priority="urgent"),
        triage={"priority": "urgent", "signals": ["data breach"], "missing_information": []},
        customer_history={"available": True, "tickets_seen": 1},
    )
    assert result["recommended_action"] == "escalate"
    assert result["review_status"] == "pending_human_review"
    assert result["requires_human_review"] is True
    assert result["external_action_executed"] is False
    assert result["draft_response"]


def test_missing_information_uses_safe_fallback_without_api_key(monkeypatch):
    from app.agents.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "")
    result = graph.run_support_resolution(
        ticket=_ticket(),
        triage={"priority": "normal", "category": "billing", "missing_information": ["invoice_or_transaction_reference"]},
        customer_history={"available": False},
    )
    assert result["recommended_action"] == "request_information"
    assert "invoice or transaction reference" in result["draft_response"]
    assert result["draft_status"] == "safe_fallback"
    assert result["review_status"] == "pending_human_review"
    assert result["evidence"] == []


def test_support_workflow_runs_all_specialists_and_requires_review(monkeypatch):
    from app.agents.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "")
    result = graph.run_support_resolution(
        ticket=_ticket(),
        triage={"priority": "normal", "category": "bug", "missing_information": []},
        customer_history={"available": False},
    )

    nodes = [event["node"] for event in result["execution_trace"]]
    assert nodes == [
        "triage_agent",
        "customer_history",
        "knowledge_agent",
        "prepare_resolution_context",
        "tools_agent",
        "resolution_agent",
        "human_review_gate",
    ]
    assert result["review_status"] == "pending_human_review"
    assert result["external_action_executed"] is False
    assert result["requires_human_review"] is True


def test_tools_agent_is_skipped_without_explicit_operator_query(monkeypatch):
    from app.agents.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "")
    result = graph.run_support_resolution(
        ticket=_ticket(),
        triage={"priority": "normal", "category": "bug", "missing_information": []},
        customer_history={"available": False},
    )
    tool_event = next(event for event in result["execution_trace"] if event["node"] == "tools_agent")
    assert tool_event["status"] == "skipped"
    assert tool_event["reason"] == "no_explicit_tool_query"
