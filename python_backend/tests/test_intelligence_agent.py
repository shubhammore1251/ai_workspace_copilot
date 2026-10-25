from types import SimpleNamespace


def test_supervisor_routes_workspace_document_requests_to_knowledge(monkeypatch):
    from app.agents.supervisor import nodes

    class FakeRouter:
        def invoke(self, messages):
            assert "Current user request" in messages[1].content
            return SimpleNamespace(route="knowledge")

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            assert schema.__name__ == "SupervisorDecision"
            return FakeRouter()

    monkeypatch.setattr(nodes, "ChatOpenAI", FakeChatOpenAI)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({
        "query": "Summarize the PDF I uploaded",
        "recent_conversation_context": "I uploaded a policy document",
    })
    assert result["route"] == "knowledge"
    assert result["execution_trace"][0]["selected_route"] == "knowledge"


def test_supervisor_routes_external_actions_to_tools(monkeypatch):
    from app.agents.supervisor import nodes

    class FakeRouter:
        def invoke(self, messages):
            return SimpleNamespace(route="tools_actions")

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            return FakeRouter()

    monkeypatch.setattr(nodes, "ChatOpenAI", FakeChatOpenAI)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({"query": "Search Gmail for the latest invoice"})
    assert result["route"] == "tools_actions"


def test_missing_api_key_falls_back_safely(monkeypatch):
    from app.agents.supervisor import nodes

    monkeypatch.setattr(nodes.settings, "openai_api_key", "")
    result = nodes.route_request({"query": "Check the attached file"})
    assert result["route"] == "general"
    assert result["execution_trace"][0]["reason"] == "openai_api_key_missing"
