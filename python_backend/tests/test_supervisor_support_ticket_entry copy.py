from types import SimpleNamespace
import uuid


def test_support_ticket_workflow_enters_main_supervisor_graph(monkeypatch):
    from app.agents.supervisor import graph as supervisor_graph

    captured = {}

    class FakeGraph:
        def invoke(self, state):
            captured.update(state)
            return {
                "support_resolution": {
                    "draft_response": "A draft for human review.",
                    "review_status": "pending_human_review",
                    "requires_human_review": True,
                    "external_action_executed": False,
                },
                "execution_trace": [
                    {"type": "routing", "selected_route": "support_resolution"},
                    {"node": "human_review_gate", "review_required": True},
                ],
            }

    monkeypatch.setattr(supervisor_graph, "agent_graph", FakeGraph())
    user_id = uuid.uuid4()
    ticket = SimpleNamespace(
        id=uuid.uuid4(),
        subject="Payment issue",
        body="I was charged twice for my subscription.",
        triage={"priority": "urgent", "customer_history": {"available": False}},
        duplicate_of=None,
    )

    result = supervisor_graph.run_support_ticket_workflow(
        db=object(), user_id=user_id, ticket=ticket, tool_query=None
    )

    assert captured["workflow_type"] == "support_ticket"
    assert captured["support_ticket"] is ticket
    assert captured["user_id"] == user_id
    assert result["review_status"] == "pending_human_review"
    assert result["external_action_executed"] is False
    assert result["execution_trace"][-1]["node"] == "human_review_gate"
