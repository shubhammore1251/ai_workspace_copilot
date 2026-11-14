from app.services.nemo_guardrails_service import check_ticket_chat_input


def test_blocks_unrelated_request_before_agent_execution():
    allowed, message = check_ticket_chat_input("What's the weather today?")
    assert allowed is False
    assert "customer support" in message


def test_allows_ticket_related_technical_question_without_nemo_installed():
    allowed, message = check_ticket_chat_input(
        "The customer reports a ReactJS rendering error. What could cause it?"
    )
    assert allowed is True
    assert message is None


def test_allows_pending_action_revision():
    allowed, message = check_ticket_chat_input(
        "Make it shorter", is_pending_action_revision=True
    )
    assert allowed is True
    assert message is None


def test_ambiguous_request_returns_clarification():
    allowed, message = check_ticket_chat_input("Can you explain this?")
    assert allowed is False
    assert "clarify how this relates" in message
