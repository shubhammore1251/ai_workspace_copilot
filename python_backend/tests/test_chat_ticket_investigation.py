from types import SimpleNamespace
import uuid


def test_chat_ticket_lookup_is_scoped_to_current_user():
    from app.agents.supervisor.graph import _find_chat_ticket

    ticket_id = uuid.uuid4()
    user_id = uuid.uuid4()
    ticket = SimpleNamespace(id=ticket_id)

    class FakeDB:
        def scalar(self, statement):
            return ticket

    found, missing = _find_chat_ticket(
        FakeDB(), user_id,
        f"Please investigate ticket {ticket_id}",
        "",
    )
    assert found is ticket
    assert missing is None


def test_chat_ticket_lookup_requires_explicit_ticket_reference():
    from app.agents.supervisor.graph import _find_chat_ticket

    class FakeDB:
        def scalar(self, statement):
            raise AssertionError("A non-ticket UUID must not trigger ticket lookup")

    found, missing = _find_chat_ticket(
        FakeDB(), uuid.uuid4(), f"Please inspect document {uuid.uuid4()}", ""
    )
    assert found is None
    assert missing is None


def test_chat_ticket_workflow_reuses_supervisor_support_resolution(monkeypatch):
    from app.agents.supervisor import graph as supervisor_graph

    ticket_id = uuid.uuid4()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    ticket = SimpleNamespace(
        id=ticket_id, subject="Refund missing", body="Refund has not arrived.",
        customer_email="buyer@example.com", source="portal", priority="high",
        category="billing", triage={}, duplicate_of=None,
    )
    monkeypatch.setattr(
        supervisor_graph, "_find_chat_ticket",
        lambda db, uid, query, context: (ticket, None),
    )

    class FakeScalars:
        def all(self):
            return []

    class FakeDB:
        def scalars(self, statement):
            return FakeScalars()

    captured = {}

    class FakeGraph:
        def invoke(self, state):
            captured.update(state)
            return {
                "support_resolution": {
                    "draft_response": "We are checking your refund.",
                    "recommended_action": "investigate",
                    "draft_status": "generated",
                    "requires_human_review": True,
                    "evidence": [],
                    "execution_trace": [{"node": "knowledge_agent", "status": "completed"}],
                }
            }

    monkeypatch.setattr(supervisor_graph, "agent_graph", FakeGraph())
    result = supervisor_graph.run_agent_workflow(
        FakeDB(), user_id, conversation_id, f"Investigate ticket {ticket_id}"
    )

    assert captured["workflow_type"] == "support_ticket"
    assert captured["support_ticket"] is ticket
    assert captured["conversation_id"] == conversation_id
    assert result["agent_result"]["data"]["ticket_id"] == str(ticket_id)
    assert result["execution"]["final_agent"] == "support_resolution"
    assert "We are checking your refund." in result["agent_result"]["summary"]


def test_chat_ticket_not_found_returns_safe_message(monkeypatch):
    from app.agents.supervisor import graph as supervisor_graph

    ticket_id = uuid.uuid4()
    monkeypatch.setattr(
        supervisor_graph, "_find_chat_ticket",
        lambda db, uid, query, context: (None, str(ticket_id)),
    )

    class FakeScalars:
        def all(self):
            return []

    class FakeDB:
        def scalars(self, statement):
            return FakeScalars()

    result = supervisor_graph.run_agent_workflow(
        FakeDB(), uuid.uuid4(), uuid.uuid4(), f"Investigate ticket {ticket_id}"
    )
    assert "couldn't find that ticket" in result["agent_result"]["summary"].lower()
    assert result["agent_result"]["data"]["ticket_not_found"] is True



def test_chat_ticket_lookup_supports_external_ticket_number_metadata():
    from app.agents.supervisor.graph import _find_chat_ticket

    ticket = SimpleNamespace(
        id=uuid.uuid4(),
        source_metadata={"provider": "zendesk", "external_ticket_id": "12345"},
    )

    class FakeScalars:
        def all(self):
            return [ticket]

    class FakeDB:
        def scalars(self, statement):
            return FakeScalars()

        def scalar(self, statement):
            return None

    found, missing = _find_chat_ticket(
        FakeDB(), uuid.uuid4(), "Please investigate ticket #12345", ""
    )
    assert found is ticket
    assert missing is None
