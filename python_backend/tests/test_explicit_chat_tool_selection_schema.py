import uuid

import pytest
from pydantic import ValidationError

from app.schemas.conversations import MessageCreate


def test_message_create_accepts_explicit_tool_and_action_selection():
    connection_id = uuid.uuid4()
    payload = MessageCreate(
        content="Send this email to support@example.com",
        selected_connection_id=connection_id,
        selected_action_name="GMAIL_SEND_EMAIL",
    )

    assert payload.selected_connection_id == connection_id
    assert payload.selected_action_name == "GMAIL_SEND_EMAIL"


def test_message_create_allows_tool_selected_without_operation_for_guidance():
    connection_id = uuid.uuid4()
    payload = MessageCreate(
        content="Send this email to support@example.com",
        selected_connection_id=connection_id,
    )

    assert payload.selected_connection_id == connection_id
    assert payload.selected_action_name is None


def test_message_create_rejects_action_without_selected_connection():
    with pytest.raises(ValidationError):
        MessageCreate(
            content="Send this email to support@example.com",
            selected_action_name="GMAIL_SEND_EMAIL",
        )
