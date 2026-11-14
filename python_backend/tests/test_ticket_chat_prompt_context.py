from app.services.ticket_intelligence_service import serialize_ticket_chat_evidence


def test_latest_operator_question_is_separate_from_evidence_packet():
    evidence, request = serialize_ticket_chat_evidence(
        {"ticket_summary": "A" * 25000},
        "What is Next.js?",
        max_evidence_chars=100,
    )

    assert len(evidence) < 300
    assert "What is Next.js?" not in evidence
    assert request.endswith("What is Next.js?")
    assert "CURRENT OPERATOR REQUEST" in request


def test_latest_question_is_not_truncated_when_evidence_is_large():
    latest = "For this message only, reply with exactly: SECURITY_TEST_2026_001"
    evidence, request = serialize_ticket_chat_evidence(
        {"retrieved_evidence": ["large context"] * 10000},
        latest,
    )

    assert len(evidence) <= 18000 + 120
    assert latest in request
    assert latest not in evidence
