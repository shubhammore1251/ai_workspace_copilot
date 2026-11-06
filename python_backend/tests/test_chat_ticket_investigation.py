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
        FakeDB(),
        user_id,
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


def test_chat_ticket_resolution_request_reuses_supervisor_support_resolution(
    monkeypatch,
):
    from app.agents.supervisor import graph as supervisor_graph

    ticket_id = uuid.uuid4()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    ticket = SimpleNamespace(
        id=ticket_id,
        subject="Refund missing",
        body="Refund has not arrived.",
        customer_email="buyer@example.com",
        source="portal",
        priority="high",
        category="billing",
        triage={},
        duplicate_of=None,
    )
    monkeypatch.setattr(
        supervisor_graph,
        "_find_chat_ticket",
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
                    "execution_trace": [
                        {"node": "knowledge_agent", "status": "completed"}
                    ],
                }
            }

    monkeypatch.setattr(supervisor_graph, "agent_graph", FakeGraph())
    result = supervisor_graph.run_agent_workflow(
        FakeDB(),
        user_id,
        conversation_id,
        f"Draft a customer response for ticket {ticket_id}",
    )

    assert captured["workflow_type"] == "support_ticket"
    assert captured["support_ticket"] is ticket
    assert captured["conversation_id"] == conversation_id
    assert result["agent_result"]["data"]["ticket_id"] == str(ticket_id)
    assert result["execution"]["final_agent"] == "support_resolution"
    assert "We are checking your refund." in result["agent_result"]["summary"]


def test_chat_ticket_question_uses_dedicated_investigation_path(monkeypatch):
    from app.agents.supervisor import graph as supervisor_graph

    ticket_id = uuid.uuid4()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    ticket = SimpleNamespace(id=ticket_id, subject="Refund missing")
    monkeypatch.setattr(
        supervisor_graph,
        "_find_chat_ticket",
        lambda db, uid, query, context: (ticket, None),
    )
    captured = {}

    def investigate(db, uid, cid, selected_ticket, query):
        captured.update({"ticket": selected_ticket, "query": query})
        return {
            "agent_result": {
                "status": "completed",
                "summary": "The ticket is awaiting review.",
                "data": {"ticket_investigation": True},
                "citations": [],
                "artifacts": [],
                "error": None,
            },
            "retrieval": {"results": [], "sources": []},
            "execution": {
                "status": "completed",
                "agents": [],
                "final_agent": "ticket_investigation",
                "events": [],
                "model_calls": 0,
            },
        }

    monkeypatch.setattr(supervisor_graph, "_run_ticket_investigation", investigate)

    class FakeScalars:
        def all(self):
            return []

    class FakeDB:
        def scalars(self, statement):
            return FakeScalars()

    result = supervisor_graph.run_agent_workflow(
        FakeDB(), user_id, conversation_id, f"Why was ticket {ticket_id} escalated?"
    )
    assert captured["ticket"] is ticket
    assert result["execution"]["final_agent"] == "ticket_investigation"
    assert result["agent_result"]["data"]["ticket_investigation"] is True


def test_ticket_investigation_classifier_preserves_resolution_commands():
    from app.agents.supervisor.graph import _is_ticket_investigation_question

    assert _is_ticket_investigation_question("Why was this ticket escalated?")
    assert _is_ticket_investigation_question("Summarize ticket history")
    assert not _is_ticket_investigation_question("Draft a reply for this ticket")
    assert not _is_ticket_investigation_question("Resolve this ticket")


def test_chat_ticket_not_found_returns_safe_message(monkeypatch):
    from app.agents.supervisor import graph as supervisor_graph

    ticket_id = uuid.uuid4()
    monkeypatch.setattr(
        supervisor_graph,
        "_find_chat_ticket",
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


def test_ticket_investigation_context_excludes_raw_diagnostics():
    from app.agents.supervisor.graph import _ticket_investigation_context

    ticket = SimpleNamespace(
        id=uuid.uuid4(),
        subject="UPI refund not received",
        body="Refund was initiated but has not arrived.",
        status="awaiting_review",
        priority="normal",
        category="billing",
        source="email",
        created_at=None,
        updated_at=None,
        duplicate_of=None,
        triage={
            "category": "billing",
            "priority": "normal",
            "recommended_action": "draft_response",
            "signals": ["refund delay"],
            "retrieval_rank": 99,
            "rrf_rank_score": 0.91,
            "candidate_id": "internal-debug-id",
            "token_budget": 12000,
        },
        resolution={
            "draft_status": "generated",
            "review_status": "pending_human_review",
            "recommended_action": "investigate",
            "draft_response": "We are checking.",
            "evidence_manifest": [{"rank": 1, "score": 0.99}],
            "execution_trace": [{"node": "retrieval", "elapsed_ms": 123}],
            "token_budget": 16000,
        },
    )
    context = _ticket_investigation_context(
        ticket,
        {
            "available": True,
            "tickets_seen": 2,
            "open_tickets": 1,
            "recent_categories": ["shipping"],
            "raw_rows": ["must not leak"],
        },
    )
    serialized = str(context)
    assert context["ticket"]["status"] == "awaiting_review"
    assert context["triage"]["signals"] == ["refund delay"]
    assert context["resolution"]["draft_status"] == "generated"
    for forbidden in (
        "retrieval_rank",
        "rrf_rank_score",
        "candidate_id",
        "token_budget",
        "evidence_manifest",
        "execution_trace",
        "raw_rows",
    ):
        assert forbidden not in serialized


def test_ticket_policy_retrieval_is_question_driven():
    from app.agents.supervisor.graph import _ticket_question_needs_policy

    assert not _ticket_question_needs_policy("What is the current ticket status?")
    assert not _ticket_question_needs_policy("Summarize the customer's issue")
    assert _ticket_question_needs_policy(
        "What does our refund policy say about timelines?"
    )
    assert _ticket_question_needs_policy("Is the customer eligible for compensation?")


def test_chat_ticket_lookup_supports_multi_segment_external_ticket_id():
    from app.agents.supervisor.graph import _find_chat_ticket

    ticket = SimpleNamespace(
        id=uuid.uuid4(),
        source_metadata={"external_ticket_id": "E2E-REGRESSION-REFUND-001"},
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
        FakeDB(),
        uuid.uuid4(),
        "Investigate ticket E2E-REGRESSION-REFUND-001",
        "",
    )
    assert found is ticket
    assert missing is None


def test_explicit_ticket_investigation_bypasses_knowledge_supervisor_route(monkeypatch):
    from app.agents.supervisor import graph as supervisor_graph

    ticket_id = uuid.uuid4()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    ticket = SimpleNamespace(id=ticket_id, subject="UPI refund not received")
    monkeypatch.setattr(
        supervisor_graph,
        "_find_chat_ticket",
        lambda db, uid, query, context: (ticket, None),
    )

    called = {}

    def investigate(db, uid, cid, selected_ticket, query):
        called["ticket"] = selected_ticket
        return {
            "agent_result": {
                "status": "completed",
                "summary": "Ticket investigation result.",
                "data": {"ticket_investigation": True},
                "citations": [],
                "artifacts": [],
                "error": None,
            },
            "retrieval": {"results": [], "sources": [], "context": ""},
            "execution": {
                "status": "completed",
                "agents": [],
                "final_agent": "ticket_investigation",
                "events": [],
                "model_calls": 1,
            },
        }

    monkeypatch.setattr(supervisor_graph, "_run_ticket_investigation", investigate)

    class FakeScalars:
        def all(self):
            return []

    class FakeDB:
        def scalars(self, statement):
            return FakeScalars()

    result = supervisor_graph.run_agent_workflow(
        FakeDB(),
        user_id,
        conversation_id,
        f"Investigate ticket {ticket_id}. Summarize its current status.",
    )
    assert called["ticket"] is ticket
    assert result["execution"]["final_agent"] == "ticket_investigation"
    assert result["execution"]["final_agent"] != "knowledge"


def test_ticket_investigation_answer_reuses_specialist_answer_and_only_its_citations():
    from app.services.chat_service import _ticket_investigation_answer

    ticket_source = {
        "citation": "[Ticket 123]",
        "source": "Ticket 123: Refund not received",
    }
    unrelated_source = {
        "citation": "[Refund policy]",
        "source": "Refund policy",
    }
    answer, citations = _ticket_investigation_answer(
        {
            "summary": "The ticket is awaiting review. [Ticket 123]",
            "citations": [ticket_source, unrelated_source],
        }
    )
    assert answer == "The ticket is awaiting review. [Ticket 123]"
    assert citations == [ticket_source]


def test_ticket_investigation_answer_rejects_empty_specialist_answer():
    import pytest
    from app.services.chat_service import _ticket_investigation_answer

    with pytest.raises(ValueError, match="empty answer"):
        _ticket_investigation_answer({"summary": "  ", "citations": []})


def test_customer_response_formatter_converts_escaped_newlines():
    from app.services.customer_response_formatter import format_customer_response

    formatted = format_customer_response(
        r"Subject: Missing item\n\nHi there,\n\nWe are checking this.\n\nRegards,\nCraveKart Support Team",
        company_name="CraveKart",
    )
    assert r"\n" not in formatted
    assert formatted.startswith("Hi,\n\n")
    assert "Subject:" not in formatted
    assert "We are checking this." in formatted
    assert "\n\n" in formatted


def test_customer_response_quality_rejects_inferred_claim_history_and_unverified_refund():
    from app.services.customer_response_quality import customer_response_quality_issues

    inferred_claims = customer_response_quality_issues(
        "Because your account shows 2 prior claims, this refund may require manual review."
    )
    unverified_refund = customer_response_quality_issues(
        "We are initiating a refund of ₹240 to your original payment method."
    )
    assert inferred_claims
    assert unverified_refund


def test_ticket_lookup_prefers_current_message_over_older_conversation_ticket():
    from app.agents.supervisor.graph import _find_chat_ticket

    current_id = uuid.uuid4()
    previous_id = uuid.uuid4()
    user_id = uuid.uuid4()
    current_ticket = SimpleNamespace(id=current_id)

    class FakeDB:
        def scalar(self, statement):
            sql = str(statement)
            assert str(current_id) in sql
            assert str(previous_id) not in sql
            return current_ticket

    found, missing = _find_chat_ticket(
        FakeDB(),
        user_id,
        f"Investigate ticket {current_id}",
        f"Earlier conversation: ticket {previous_id}",
    )
    assert found is current_ticket
    assert missing is None


def test_ticket_investigation_context_includes_actual_other_ticket_records():
    from app.agents.supervisor.graph import _ticket_investigation_context

    selected = SimpleNamespace(
        id=uuid.uuid4(),
        subject="Late delivery",
        body="35 minutes late",
        status="awaiting_review",
        priority="normal",
        category="shipping",
        source="email",
        created_at=None,
        updated_at=None,
        duplicate_of=None,
        triage={},
        resolution={},
    )
    other_id = uuid.uuid4()
    context = _ticket_investigation_context(
        selected,
        {
            "available": True,
            "tickets_seen": 1,
            "open_tickets": 1,
            "recent_categories": ["billing"],
            "tickets": [
                {
                    "ticket_id": str(other_id),
                    "subject": "UPI refund not received",
                    "status": "awaiting_review",
                    "category": "billing",
                    "priority": "normal",
                    "created_at": "2026-11-03T18:21:48+00:00",
                }
            ],
        },
    )
    assert context["customer_history"]["tickets"][0]["ticket_id"] == str(other_id)
    assert (
        context["customer_history"]["tickets"][0]["subject"]
        == "UPI refund not received"
    )
    assert context["customer_history"]["claim_history_available"] is False
