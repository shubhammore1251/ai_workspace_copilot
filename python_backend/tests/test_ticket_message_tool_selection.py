from app.models.ticket_intelligence import TicketConversationMessage


def test_ticket_conversation_message_persists_tool_selection():
    message = TicketConversationMessage(
        conversation_id=None,
        role="user",
        content="Send the drafted email",
        tool_selection={
            "connection_id": "00000000-0000-0000-0000-000000000001",
            "provider": "gmail",
            "action_name": "GMAIL_SEND_EMAIL",
        },
    )

    assert message.tool_selection["provider"] == "gmail"
    assert message.tool_selection["action_name"] == "GMAIL_SEND_EMAIL"
    assert "tool_selection" in TicketConversationMessage.__table__.columns
