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


def test_customer_draft_prompt_prioritizes_relevance_and_hides_internal_policy():
    from app.agents.support_resolution.graph import DRAFT_SYSTEM_PROMPT

    assert "not writing a policy summary" in DRAFT_SYSTEM_PROMPT
    assert "normally 2-4 short sentences" in DRAFT_SYSTEM_PROMPT
    assert "Ask only for information that is essential" in DRAFT_SYSTEM_PROMPT
    assert "Never expose internal policy codes" in DRAFT_SYSTEM_PROMPT
    assert "Do not mention document names, retrieval, citations" in DRAFT_SYSTEM_PROMPT


def test_draft_context_does_not_duplicate_retrieved_knowledge():
    from app.agents.support_resolution import graph

    context = {
        "ticket": {"subject": "Refund status", "body": "Where is my refund?"},
        "triage": {"missing_information": []},
        "customer_history": {"available": False},
        "duplicate_of": None,
        "knowledge_evidence": [
            {"source": "Refund Policy", "citation": "[Refund Policy, page 2]", "content": "Refunds are reviewed after cancellation."}
        ],
    }

    class FakeResponse:
        content = "Please share your order ID so we can check the refund status."

    captured = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, messages):
            captured["messages"] = messages
            return FakeResponse()

    import sys
    from types import ModuleType

    fake_module = ModuleType("langchain_openai")
    fake_module.ChatOpenAI = FakeChatOpenAI
    sys.modules["langchain_openai"] = fake_module
    graph.settings.openai_api_key = "test-key"

    result = graph._draft_response({
        "recommended_action": "draft_response",
        "prepared_context": context,
        "knowledge_context": "DUPLICATED FULL KNOWLEDGE TEXT",
    })

    human_content = captured["messages"][1].content
    assert "Refund Policy" in human_content
    assert "DUPLICATED FULL KNOWLEDGE TEXT" not in human_content
    assert result["draft_status"] == "generated"


def test_customer_draft_prompt_prioritizes_relevance_and_hides_internal_policy():
    from app.agents.support_resolution.graph import DRAFT_SYSTEM_PROMPT

    assert "not writing a policy summary" in DRAFT_SYSTEM_PROMPT
    assert "normally 2-4 short sentences" in DRAFT_SYSTEM_PROMPT
    assert "Ask only for information that is essential" in DRAFT_SYSTEM_PROMPT
    assert "Never expose internal policy codes" in DRAFT_SYSTEM_PROMPT
    assert "Do not mention document names, retrieval, citations" in DRAFT_SYSTEM_PROMPT


def test_draft_context_does_not_duplicate_retrieved_knowledge(monkeypatch):
    from app.agents.support_resolution import graph
    import sys
    from types import ModuleType

    class FakeResponse:
        content = "Please share your order ID so we can check the refund status."

    captured = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, messages):
            captured["messages"] = messages
            return FakeResponse()

    fake_module = ModuleType("langchain_openai")
    fake_module.ChatOpenAI = FakeChatOpenAI
    monkeypatch.setitem(sys.modules, "langchain_openai", fake_module)
    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")

    context = {
        "ticket": {"subject": "Refund status", "body": "Where is my refund?"},
        "triage": {"missing_information": []},
        "customer_history": {"available": False},
        "duplicate_of": None,
        "knowledge_evidence": [
            {"source": "Refund Policy", "citation": "[Refund Policy, page 2]", "content": "Refunds are reviewed after cancellation."}
        ],
    }
    result = graph._draft_response({
        "recommended_action": "draft_response",
        "prepared_context": context,
        "knowledge_context": "DUPLICATED FULL KNOWLEDGE TEXT",
    })

    human_content = captured["messages"][1].content
    assert "Refund Policy" in human_content
    assert "DUPLICATED FULL KNOWLEDGE TEXT" not in human_content
    assert result["draft_status"] == "generated"

def test_response_refinement_runs_as_second_llm_pass_and_enforces_600_chars(monkeypatch):
    from app.agents.support_resolution import graph
    import sys
    from types import ModuleType

    class FakeResponse:
        def __init__(self, content):
            self.content = content

    calls = []

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, messages):
            calls.append(messages)
            if len(calls) == 1:
                return FakeResponse("Initial long policy-heavy draft " * 30)
            return FakeResponse(
                "Hi,\n\nI'm sorry your payment was deducted without an order confirmation. "
                "Please share your transaction reference so we can check the payment.\n\n"
                "Regards,\nCooperSpace Support Team"
            )

    fake_module = ModuleType("langchain_openai")
    fake_module.ChatOpenAI = FakeChatOpenAI
    monkeypatch.setitem(sys.modules, "langchain_openai", fake_module)
    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")

    context = {
        "ticket": {"subject": "Payment deducted", "body": "Payment was deducted but I received no order confirmation."},
        "triage": {"missing_information": []},
        "customer_history": {"available": False},
        "duplicate_of": None,
        "knowledge_evidence": [{"content": "Relevant payment verification policy."}],
    }
    result = graph._draft_response({"recommended_action": "draft_response", "prepared_context": context})

    assert len(calls) == 2
    assert "payment was deducted" in calls[1][1].content.lower()
    assert "600" in calls[1][0].content
    assert len(result["draft_response"]) <= 600
    assert result["draft_status"] == "generated"
    assert any(event["node"] == "response_refinement" for event in result["execution_trace"])


def test_character_limit_preserves_customer_response_closing():
    from app.agents.support_resolution.graph import _enforce_customer_response_limit

    value = "Hi,\n\n" + ("This is an unnecessarily long explanation. " * 30) + "\n\nRegards,\nCooperSpace Support Team"
    result = _enforce_customer_response_limit(value, 600)

    assert len(result) <= 600
    assert result.endswith("Regards,\nCooperSpace Support Team")
