"""Cross-user ownership regression tests for read and mutation operations.

Run from the backend root:
    pytest tests/test_user_data_isolation.py -v

The DB stub deliberately returns no row for resources owned by another user.
The tests additionally inspect generated SQL for the requesting user's ID and
assert that mutation methods (delete/commit) are never reached.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.api.automations import (
    AutomationRuleUpdate,
    delete_rule,
    update_rule,
)
from app.api.connectors import (
    delete_support_mailbox,
    get_owned_connection,
    update_support_mailbox,
)
from app.api.files import (
    delete_user_file,
    get_owned_conversation,
    get_owned_file,
    get_owned_ticket_conversation,
)
from app.api.pending_actions import deny_action
from app.api.tickets import (
    delete_ticket_conversation,
    get_ticket,
    rename_ticket_conversation,
)
from app.services.pending_action_service import (
    _owned_action,
    approve_and_execute_pending_action,
    deny_pending_action,
)


class MissingForeignResourceDB:
    """Capture ownership queries and simulate no matching foreign-owned row."""

    def __init__(self) -> None:
        self.statements = []
        self.commit_calls = 0
        self.delete_calls = 0

    def scalar(self, statement):
        self.statements.append(statement)
        return None

    def commit(self):
        self.commit_calls += 1

    def delete(self, _instance):
        self.delete_calls += 1

    def assert_scoped_to(self, owner_id: uuid.UUID, *owner_columns: str) -> None:
        assert self.statements, "Expected an ownership-scoped database query"
        compiled = self.statements[-1].compile(dialect=postgresql.dialect())
        sql = str(compiled).lower()
        params = compiled.params
        assert any(column.lower() in sql for column in owner_columns), (
            f"Query did not include an ownership predicate: {sql}"
        )
        assert owner_id in params.values(), (
            f"Query did not bind the requesting user's ID; bound values were {params}"
        )

    def assert_no_mutation(self):
        assert self.commit_calls == 0, "A foreign resource must never be committed"
        assert self.delete_calls == 0, "A foreign resource must never be deleted"


def _assert_not_found(call, db, owner_id, *columns):
    with pytest.raises(HTTPException) as error:
        call()
    assert error.value.status_code == 404
    db.assert_scoped_to(owner_id, *columns)
    db.assert_no_mutation()


def test_user_cannot_read_another_users_ticket():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: get_ticket(uuid.uuid4(), db, SimpleNamespace(id=user_b_id)),
        db,
        user_b_id,
        "support_tickets.user_id",
    )


def test_user_cannot_read_another_users_file():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: get_owned_file(
            db, uuid.uuid4(), user_b_id, conversation_id=None, workspace_scope=True
        ),
        db,
        user_b_id,
        "file_records.user_id",
    )


def test_user_cannot_read_another_users_global_chat_conversation():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: get_owned_conversation(db, uuid.uuid4(), user_b_id),
        db,
        user_b_id,
        "conversations.user_id",
    )


def test_user_cannot_read_another_users_ticket_conversation_or_ticket():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: get_owned_ticket_conversation(
            db, uuid.uuid4(), uuid.uuid4(), user_b_id
        ),
        db,
        user_b_id,
        "ticket_conversations.user_id",
    )


def test_user_cannot_access_another_users_connected_account():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: get_owned_connection(db, SimpleNamespace(id=user_b_id), uuid.uuid4()),
        db,
        user_b_id,
        "connector_connections.user_id",
    )


def test_user_cannot_access_another_users_pending_action():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: _owned_action(db, user_b_id, uuid.uuid4()),
        db,
        user_b_id,
        "pending_actions.user_id",
    )


def test_user_cannot_rename_another_users_ticket_conversation():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: rename_ticket_conversation(
            uuid.uuid4(),
            uuid.uuid4(),
            {"title": "Hijacked"},
            db,
            SimpleNamespace(id=user_b_id),
        ),
        db,
        user_b_id,
        "ticket_conversations.user_id",
    )


def test_user_cannot_delete_another_users_ticket_conversation():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: delete_ticket_conversation(
            uuid.uuid4(), uuid.uuid4(), db, SimpleNamespace(id=user_b_id)
        ),
        db,
        user_b_id,
        "ticket_conversations.user_id",
    )


def test_user_cannot_update_another_users_support_mailbox():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: update_support_mailbox(
            uuid.uuid4(),
            SimpleNamespace(model_dump=lambda **_: {"batch_size": 10}),
            SimpleNamespace(id=user_b_id),
            db,
        ),
        db,
        user_b_id,
        "support_mailboxes.user_id",
    )


def test_user_cannot_delete_another_users_support_mailbox():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: delete_support_mailbox(uuid.uuid4(), SimpleNamespace(id=user_b_id), db),
        db,
        user_b_id,
        "support_mailboxes.user_id",
    )


def test_user_cannot_update_another_users_automation_rule():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: update_rule(
            uuid.uuid4(),
            AutomationRuleUpdate(name="Changed rule"),
            db,
            SimpleNamespace(id=user_b_id),
        ),
        db,
        user_b_id,
        "automation_rules.user_id",
    )


def test_user_cannot_delete_another_users_automation_rule():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: delete_rule(uuid.uuid4(), db, SimpleNamespace(id=user_b_id)),
        db,
        user_b_id,
        "automation_rules.user_id",
    )


def test_user_cannot_delete_another_users_workspace_file():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: delete_user_file(
            uuid.uuid4(),
            conversation_id=None,
            ticket_id=None,
            ticket_conversation_id=None,
            scope="workspace",
            user=SimpleNamespace(id=user_b_id),
            db=db,
        ),
        db,
        user_b_id,
        "file_records.user_id",
    )


def test_user_cannot_deny_another_users_pending_action():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: deny_pending_action(db, user_b_id, uuid.uuid4()),
        db,
        user_b_id,
        "pending_actions.user_id",
    )


def test_user_cannot_approve_another_users_pending_action():
    user_b_id = uuid.uuid4()
    db = MissingForeignResourceDB()
    _assert_not_found(
        lambda: approve_and_execute_pending_action(db, user_b_id, uuid.uuid4()),
        db,
        user_b_id,
        "pending_actions.user_id",
    )
