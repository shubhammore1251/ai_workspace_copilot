from types import SimpleNamespace
from unittest.mock import Mock
import uuid

from app.api.pending_actions import _action_outcome_message, _assistant_result_message


def _action(**overrides):
    values = {
        "id": uuid.uuid4(),
        "ticket_conversation_id": uuid.uuid4(),
        "provider": "gmail",
        "tool_name": "GMAIL_SEND_EMAIL",
        "arguments": {"recipient_email": "customer@example.com"},
        "status": "executed",
        "error_detail": None,
        "error_code": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_action_result_is_persisted_as_assistant_message():
    db = Mock()
    db.scalar.return_value = SimpleNamespace(updated_at=None)
    db.scalars.return_value.all.return_value = []
    action = _action()

    result = _assistant_result_message(db, uuid.uuid4(), action)

    persisted = db.add.call_args.args[0]
    assert persisted.role == "assistant"
    assert persisted.content == "Email sent successfully to customer@example.com."
    assert persisted.tool_selection["pending_action_id"] == str(action.id)
    assert persisted.tool_selection["status"] == "executed"
    assert result["id"] == str(persisted.id)
    db.commit.assert_called_once()


def test_action_result_is_idempotent_for_same_pending_action():
    action = _action(status="failed", error_detail="Slack API returned 403")
    existing = SimpleNamespace(
        id=uuid.uuid4(),
        role="assistant",
        content="Previously persisted failure.",
        citations=[],
        tool_selection={"pending_action_id": str(action.id)},
        created_at=None,
    )
    db = Mock()
    db.scalar.return_value = SimpleNamespace(updated_at=None)
    db.scalars.return_value.all.return_value = [existing]

    result = _assistant_result_message(db, uuid.uuid4(), action)

    assert result["content"] == "Previously persisted failure."
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_failed_action_message_includes_actual_failure_reason():
    action = _action(status="failed", error_detail="Slack API returned 403")
    assert _action_outcome_message(action) == (
        "GMAIL_SEND_EMAIL failed. Slack API returned 403"
    )
