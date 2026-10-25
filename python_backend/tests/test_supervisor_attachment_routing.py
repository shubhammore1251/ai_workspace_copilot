from types import SimpleNamespace

from app.agents.supervisor import nodes


def test_uploaded_document_route_is_knowledge(monkeypatch):
    class FakeRouter:
        def invoke(self, messages):
            return SimpleNamespace(route="knowledge")

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema):
            assert schema.__name__ == "SupervisorDecision"
            return FakeRouter()

    monkeypatch.setattr(nodes, "ChatOpenAI", FakeChatOpenAI)
    monkeypatch.setattr(nodes.settings, "openai_api_key", "test-key")
    result = nodes.route_request({"query": "Please inspect the PDF I uploaded and summarize it."})
    assert result["route"] == "knowledge"


def test_missing_api_key_falls_back_to_general(monkeypatch):
    monkeypatch.setattr(nodes.settings, "openai_api_key", "")
    result = nodes.route_request({"query": "Check the attached file"})
    assert result["route"] == "general"
    assert result["execution_trace"][0]["reason"] == "openai_api_key_missing"
