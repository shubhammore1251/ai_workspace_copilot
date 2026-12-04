from types import ModuleType, SimpleNamespace
import sys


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


def test_urgent_ticket_generates_contextual_customer_friendly_draft(monkeypatch):
    from app.agents.graphs.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")
    captured = []

    class FakeResponse:
        def __init__(self, content):
            self.content = content

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, *messages):
            captured.append(messages)
            if len(captured) == 1:
                return FakeResponse(
                    "Hi, we understand that multiple customers are unable to access "
                    "the application. Our support team will review the reported issue "
                    "and share an update when verified information is available."
                )
            return FakeResponse(
                "Hi, we understand that multiple customers are unable to access "
                "the application. Our support team will review the reported issue "
                "and share an update when verified information is available."
            )

    monkeypatch.setattr(
        "app.agents.graphs.support_resolution.nodes.generate_response.create_chat_model",
        FakeChatOpenAI,
    )

    urgent_ticket = _ticket(priority="urgent")
    urgent_ticket.subject = "Customers unable to sign in"
    urgent_ticket.body = (
        "Multiple customers are unable to log in to the production application."
    )
    result = graph.run_support_resolution(
        ticket=urgent_ticket,
        triage={
            "priority": "urgent",
            "signals": ["production down"],
            "missing_information": [],
        },
        customer_history={"available": True, "tickets_seen": 1},
    )

    assert result["recommended_action"] == "escalate"
    assert result["review_status"] == "pending_human_review"
    assert result["requires_human_review"] is True
    assert result["external_action_executed"] is False
    assert result["draft_status"] == "generated"
    assert len(captured) == 2
    generation_context = captured[0][1].content
    assert '"recommended_action": "escalate"' in generation_context


def test_missing_information_uses_safe_fallback_without_api_key(monkeypatch):
    from app.agents.graphs.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "")

    result = graph.run_support_resolution(
        ticket=_ticket(),
        triage={
            "priority": "normal",
            "category": "billing",
            "missing_information": ["invoice_or_transaction_reference"],
        },
        customer_history={"available": False},
    )

    assert "invoice or transaction reference" in result["draft_response"]
    assert result["recommended_action"] == "request_information"
    assert result["draft_status"] == "safe_fallback"
    assert result["review_status"] == "pending_human_review"
    assert result["evidence"] == []


def test_support_workflow_runs_all_specialists_and_requires_review(monkeypatch):
    from app.agents.graphs.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "")

    result = graph.run_support_resolution(
        ticket=_ticket(),
        triage={
            "priority": "normal",
            "category": "bug",
            "missing_information": [],
        },
        customer_history={"available": False},
    )

    nodes = [event["node"] for event in result["execution_trace"]]
    assert all(
        event.get("node_elapsed_ms") is not None for event in result["execution_trace"]
    )

    assert nodes == [
        "triage_agent",
        "customer_history",
        "query_rewrite",
        "knowledge_agent",
        "build_knowledge_context",
        "process_evidence",
        "evidence_context",
        "tools_agent",
        "prepare_resolution_context",
        "build_context",
        "resolution_agent",
        "evaluate_response",
        "human_review_gate",
    ]

    assert result["review_status"] == "pending_human_review"
    assert result["external_action_executed"] is False
    assert result["requires_human_review"] is True


def test_tools_agent_is_skipped_without_explicit_operator_query(monkeypatch):
    from app.agents.graphs.support_resolution import graph

    monkeypatch.setattr(graph.settings, "openai_api_key", "")

    result = graph.run_support_resolution(
        ticket=_ticket(),
        triage={
            "priority": "normal",
            "category": "bug",
            "missing_information": [],
        },
        customer_history={"available": False},
    )

    tool_event = next(
        event for event in result["execution_trace"] if event["node"] == "tools_agent"
    )

    assert tool_event["status"] == "skipped"
    assert tool_event["reason"] == "no_explicit_tool_query"


def test_customer_draft_prompt_prioritizes_relevance_and_hides_internal_policy():
    from app.agents.graphs.support_resolution.graph import DRAFT_SYSTEM_PROMPT

    assert "not writing a policy summary" in DRAFT_SYSTEM_PROMPT
    assert "normally 2-4 clear sentences" in DRAFT_SYSTEM_PROMPT
    assert "Ask only for information that is essential" in DRAFT_SYSTEM_PROMPT
    assert "Never expose internal policy codes" in DRAFT_SYSTEM_PROMPT
    assert "Do not mention document names, retrieval, citations" in DRAFT_SYSTEM_PROMPT
    assert (
        "Never ask an ordinary customer to inspect an API response"
        in DRAFT_SYSTEM_PROMPT
    )
    assert "When no relevant knowledge document is found" in DRAFT_SYSTEM_PROMPT


def test_draft_context_does_not_duplicate_retrieved_knowledge(monkeypatch):
    from app.agents.graphs.support_resolution import graph

    class FakeResponse:
        content = "Please share your order ID so we can check the refund status."

    captured = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, *messages):
            captured["messages"] = messages
            return FakeResponse()

    from app.agents.graphs.support_resolution.nodes import generate_response

    monkeypatch.setattr(generate_response, "create_chat_model", FakeChatOpenAI)
    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")

    context = {
        "ticket": {
            "subject": "Refund status",
            "body": "Where is my refund?",
        },
        "triage": {"missing_information": []},
        "customer_history": {"available": False},
        "duplicate_of": None,
        "knowledge_evidence": [
            {
                "source": "Refund Policy",
                "citation": "[Refund Policy, page 2]",
                "content": "Refunds are reviewed after cancellation.",
            }
        ],
    }

    result = graph._draft_response(
        {
            "recommended_action": "draft_response",
            "prepared_context": context,
            "knowledge_context": "DUPLICATED FULL KNOWLEDGE TEXT",
        }
    )

    human_content = captured["messages"][0][1].content

    assert "Refund Policy" in human_content
    assert "DUPLICATED FULL KNOWLEDGE TEXT" not in human_content
    assert result["draft_status"] == "generated"


def test_response_refinement_runs_as_second_llm_pass_and_enforces_1200_chars(
    monkeypatch,
):
    from app.agents.graphs.support_resolution import graph

    class FakeResponse:
        def __init__(self, content):
            self.content = content

    calls = []

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, *messages):
            calls.append(messages)

            if len(calls) == 1:
                return FakeResponse("Initial long policy-heavy draft " * 30)

            return FakeResponse(
                "Hi,\n\n"
                "I'm sorry your payment was deducted without an order confirmation. "
                "Please share your transaction reference so we can check the payment.\n\n"
                "Regards,\nCooperSpace Support Team"
            )

    from app.agents.graphs.support_resolution.nodes import generate_response

    monkeypatch.setattr(generate_response, "create_chat_model", FakeChatOpenAI)
    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")

    context = {
        "ticket": {
            "subject": "Payment deducted",
            "body": ("Payment was deducted but I received no order confirmation."),
        },
        "triage": {"missing_information": []},
        "customer_history": {"available": False},
        "duplicate_of": None,
        "knowledge_evidence": [{"content": "Relevant payment verification policy."}],
    }

    result = graph._draft_response(
        {
            "recommended_action": "draft_response",
            "prepared_context": context,
        }
    )

    assert len(calls) == 2
    assert "payment was deducted" in calls[1][0][1].content.lower()
    assert "1200" in calls[1][0][0].content
    assert len(result["draft_response"]) <= 1200
    assert result["draft_status"] == "generated"

    resolution_event = next(
        event
        for event in result["execution_trace"]
        if event["node"] == "resolution_agent"
    )

    assert resolution_event["generation_status"] == "completed"
    assert resolution_event["refinement_status"] == "completed"


def test_character_limit_preserves_customer_response_closing():
    from app.agents.graphs.support_resolution.graph import (
        _enforce_customer_response_limit,
    )

    value = (
        "Hi,\n\n"
        + ("This is an unnecessarily long explanation. " * 30)
        + "\n\nRegards,\nCooperSpace Support Team"
    )

    result = _enforce_customer_response_limit(value, 600)

    assert len(result) <= 600
    assert result.endswith("Regards,\nCooperSpace Support Team")


def test_policy_dump_is_rejected_and_refinement_retried(monkeypatch):
    from app.agents.graphs.support_resolution import graph

    class FakeResponse:
        def __init__(self, content):
            self.content = content

    calls = []

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, *messages):
            calls.append(messages)

            if len(calls) == 1:
                return FakeResponse("Here is a summary of the refund policy.")

            if len(calls) == 2:
                return FakeResponse(
                    "Refund eligibility depends on the order stage. "
                    "After preparation begins, supervisor approval is required."
                )

            return FakeResponse(
                "Refund eligibility depends on your order's current stage. "
                "Please share your order ID so we can check the options for your order."
            )

    from app.agents.graphs.support_resolution.nodes import generate_response

    monkeypatch.setattr(generate_response, "create_chat_model", FakeChatOpenAI)
    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")

    context = {
        "ticket": {
            "subject": "Refund policy question",
            "body": ("Could you explain your refund policy and applicable timelines?"),
        },
        "triage": {"missing_information": []},
        "customer_history": {"available": False},
        "knowledge_evidence": [{"content": "Refunds depend on the order stage."}],
    }

    result = graph._draft_response(
        {
            "recommended_action": "draft_response",
            "prepared_context": context,
        }
    )

    assert len(calls) == 3
    assert result["draft_status"] == "generated"
    assert "supervisor" not in result["draft_response"].lower()
    assert result["draft_response"].startswith("Hi,")
    assert result["draft_response"].endswith("Regards,\nSupport Team")
    assert len(result["draft_response"]) <= 1200


def test_invalid_policy_dump_after_retry_uses_safe_fallback(monkeypatch):
    from app.agents.graphs.support_resolution import graph

    class FakeResponse:
        content = (
            "Refund eligibility:\n"
            "- Full refund before preparation.\n"
            "- Supervisor approval after preparation."
        )

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def invoke(self, *messages):
            return FakeResponse()

    from app.agents.graphs.support_resolution.nodes import generate_response

    monkeypatch.setattr(generate_response, "create_chat_model", FakeChatOpenAI)
    monkeypatch.setattr(graph.settings, "openai_api_key", "test-key")

    context = {
        "ticket": {
            "subject": "Refund policy question",
            "body": "Could you explain your refund policy?",
        },
        "triage": {"missing_information": []},
        "customer_history": {"available": False},
        "knowledge_evidence": [],
    }

    result = graph._draft_response(
        {
            "recommended_action": "draft_response",
            "prepared_context": context,
        }
    )

    assert result["draft_status"] == "safe_fallback"
    assert "order ID" in result["draft_response"]
    assert "supervisor" not in result["draft_response"].lower()
    assert len(result["draft_response"]) <= 1200


def test_customer_response_quality_validator_rejects_bullets_and_internal_approval():
    from app.services.customer_response_quality import (
        customer_response_quality_issues,
    )

    bullet_dump = (
        "Here is the policy:\n"
        "- Full refund before preparation.\n"
        "- Partial refund after preparation."
    )

    internal = (
        "Refund eligibility depends on the order stage. "
        "Supervisor approval is required."
    )

    assert customer_response_quality_issues(bullet_dump)
    assert customer_response_quality_issues(internal)

    assert not customer_response_quality_issues(
        "Hi,\n\n"
        "Please share your order ID so we can check your refund options.\n\n"
        "Regards,\nSupport Team"
    )


def test_knowledge_agent_does_not_rerank_retrieval_service_results_again(monkeypatch):
    from app.agents.graphs.support_resolution import graph
    from app.agents.graphs.support_resolution.services import (
        retrieval_service as support_retrieval_service,
    )

    expected_score = 0.87654321
    monkeypatch.setattr(
        support_retrieval_service,
        "retrieve_workspace",
        lambda *args, **kwargs: {
            "results": [
                {
                    "content": "Eligible refunds are processed within five business days.",
                    "metadata": {
                        "file_id": "file-1",
                        "filename": "Refund Policy.pdf",
                        "page": 2,
                        "chunk_index": 4,
                    },
                    "score": expected_score,
                    "rank": 1,
                    "retrieval_method": "reranked",
                }
            ],
            "retrieval_diagnostics": {"workspace": {"reranked_hit_count": 1}},
        },
    )
    monkeypatch.setattr(
        support_retrieval_service,
        "retrieve_workspace_documents",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("Conversation fallback should not run")
        ),
    )

    result = graph._retrieve_knowledge(
        {
            "db": object(),
            "user_id": "user-1",
            "ticket": {"subject": "Refund timeline", "body": "When will it arrive?"},
        }
    )

    assert result["evidence"][0]["score"] == expected_score
    event = result["execution_trace"][0]
    assert (
        event["retrieval_diagnostics"]["workspace_query_1"]["workspace"][
            "reranked_hit_count"
        ]
        == 1
    )
    assert result["execution_trace"][1]["node"] == "build_knowledge_context"


def test_login_incident_fallback_is_contextual_and_non_technical():
    from app.services.customer_response_quality import safe_customer_response_fallback

    response = safe_customer_response_fallback(
        {
            "company_name": "Crave Cart",
            "ticket": {
                "subject": "Customers unable to log in",
                "body": "Multiple customers cannot log in to Crave Cart.",
            },
            "triage": {"missing_information": []},
        },
        company_name="Crave Cart",
    )

    assert "trouble signing in" in response.lower()
    assert "approximate time" in response.lower()
    assert "api" not in response.lower()
    assert "cookie" not in response.lower()
