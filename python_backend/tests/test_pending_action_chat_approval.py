from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

from app.services import chat_service


class FakeDB:
    def __init__(self, actions):
        self.actions = actions
        self.added = []
        self.commits = 0

    def scalars(self, _statement):
        return SimpleNamespace(all=lambda: self.actions)

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.commits += 1

    def refresh(self, _item):
        return None


def _pending_action():
    return SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        status="pending_approval",
        summary="gmail · GMAIL_SEND_EMAIL — to: test@example.com",
        provider="gmail",
        tool_name="GMAIL_SEND_EMAIL",
        requested_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        error_detail=None,
        error_code=None,
    )


def test_chat_approve_executes_the_single_persisted_action(monkeypatch):
    action = _pending_action()
    db = FakeDB([action])
    execute = Mock(return_value=SimpleNamespace(**{**vars(action), "status": "executed"}))
    monkeypatch.setattr(chat_service, "approve_and_execute_pending_action", execute)

    assistant, execution = chat_service._handle_pending_action_command(
        db, action.user_id, action.conversation_id, "approve"
    )

    execute.assert_called_once_with(db, action.user_id, action.id)
    assert assistant.content.startswith("Action completed successfully:")
    assert execution["events"][0]["pending_action_id"] == str(action.id)
    assert execution["pending_action"]["status"] == "executed"


def test_chat_approval_does_not_guess_when_multiple_actions_are_pending():
    first = _pending_action()
    second = _pending_action()
    second.user_id = first.user_id
    second.conversation_id = first.conversation_id
    db = FakeDB([first, second])

    assistant, execution = chat_service._handle_pending_action_command(
        db, first.user_id, first.conversation_id, "approve"
    )

    assert "multiple pending actions" in assistant.content.lower()
    assert str(first.id) in assistant.content
    assert str(second.id) in assistant.content
    assert execution["status"] == "waiting_for_user"
    assert db.commits == 1


def test_chat_approval_reports_no_action_without_calling_llm():
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    db = FakeDB([])

    assistant, execution = chat_service._handle_pending_action_command(
        db, user_id, conversation_id, "approve"
    )

    assert assistant.content == (
        "There is no pending action to approve or cancel in this conversation."
    )
    assert execution["final_agent"] == "pending_actions"
    assert execution["model_calls"] == 0
