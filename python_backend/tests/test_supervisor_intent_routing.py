from types import SimpleNamespace

from app.agents.supervisor import nodes


def _patch_router(monkeypatch, route):
    class FakeRouter:
        def invoke(self, messages):
            return SimpleNamespace(route=route)

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            assert schema.__name__ == "SupervisorDecision"
            return FakeRouter()

    monkeypatch.setattr(nodes, "ChatOpenAI", FakeChatOpenAI)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")


def test_supervisor_respects_knowledge_route(monkeypatch):
    _patch_router(monkeypatch, "knowledge")
    result = nodes.route_request({"query": "Summarize my uploaded PDF"})
    assert result["route"] == "knowledge"
    assert result["execution_trace"][0]["reason"] == "llm_route_decision"


def test_supervisor_respects_general_route(monkeypatch):
    _patch_router(monkeypatch, "general")
    result = nodes.route_request({"query": "Explain Python decorators"})
    assert result["route"] == "general"


def test_supervisor_respects_out_of_scope_route(monkeypatch):
    _patch_router(monkeypatch, "out_of_scope")
    result = nodes.route_request({"query": "Operate my physical washing machine"})
    assert result["route"] == "out_of_scope"


def test_supervisor_respects_connected_tool_route(monkeypatch):
    _patch_router(monkeypatch, "tools_actions")
    result = nodes.route_request({"query": "Search my Gmail"})
    assert result["route"] == "tools_actions"


def test_missing_api_key_uses_conservative_fallback(monkeypatch):
    monkeypatch.setattr(nodes.settings, "openai_api_key", "")
    result = nodes.route_request({"query": "Check the attached file"})
    assert result["route"] == "knowledge"
    assert result["execution_trace"][0]["reason"] == "openai_api_key_missing"


def test_policy_question_forces_knowledge_before_llm(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("LLM router must not override evidence-first policy routing")

    monkeypatch.setattr(nodes, "ChatOpenAI", fail_if_called)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({"query": "What is the time window for requesting a replacement after delivery?"})
    assert result["route"] == "knowledge"
    assert result["execution_trace"][0]["reason"] == "evidence_first_rule"


def test_weather_question_forces_knowledge_web_evidence_path(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("LLM router must not bypass current-information routing")

    monkeypatch.setattr(nodes, "ChatOpenAI", fail_if_called)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({"query": "What is today's weather in Mumbai?"})
    assert result["route"] == "knowledge"
    assert result["execution_trace"][0]["reason"] == "evidence_first_rule"


def test_general_coding_question_can_still_use_general_route(monkeypatch):
    _patch_router(monkeypatch, "general")
    result = nodes.route_request({"query": "Explain Python decorators"})
    assert result["route"] == "general"


def test_fetch_recent_emails_from_connected_gmail_routes_to_tools(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("Explicit connected-account reads must not use LLM routing")

    monkeypatch.setattr(nodes, "ChatOpenAI", fail_if_called)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({
        "query": (
            "Fetch the 3 most recent emails from my connected Gmail account. "
            "For each email, show the sender, subject, received date, and a brief summary."
        )
    })

    assert result["route"] == "tools_actions"
    assert result["execution_trace"][0]["reason"] == "explicit_tool_action"
    assert result["execution_trace"][0]["selected_route"] == "tools_actions"


def test_recent_gmail_search_routes_to_tools_before_current_information(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("Gmail reads must not use the knowledge/web route")

    monkeypatch.setattr(nodes, "ChatOpenAI", fail_if_called)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({"query": "Search my Gmail for emails received in the last 7 days"})

    assert result["route"] == "tools_actions"


def test_public_current_information_still_routes_to_knowledge(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("Current public information must use knowledge routing")

    monkeypatch.setattr(nodes, "ChatOpenAI", fail_if_called)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({"query": "What is the latest weather forecast for Mumbai?"})

    assert result["route"] == "knowledge"
    assert result["execution_trace"][0]["reason"] == "evidence_first_rule"
