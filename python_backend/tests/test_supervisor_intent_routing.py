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
