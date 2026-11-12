from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services import ticket_email_service as service


class FakeDb:
    def __init__(self, ticket, connection, mailbox):
        self.ticket = ticket
        self.connection = connection
        self.mailbox = mailbox
        self.scalar_calls = 0
        self.commits = 0

    def scalar(self, statement):
        self.scalar_calls += 1
        return self.ticket if self.scalar_calls == 1 else self.connection

    def get(self, model, key):
        return self.mailbox

    def commit(self):
        self.commits += 1

    def refresh(self, instance):
        return None


def make_context():
    user_id = uuid4()
    ticket_id = uuid4()
    connection_id = uuid4()
    mailbox_id = uuid4()

    ticket = SimpleNamespace(
        id=ticket_id,
        user_id=user_id,
        status="approved_for_manual_send",
        customer_email="customer@example.test",
        source_metadata={
            "provider": "gmail",
            "connector_connection_id": str(connection_id),
            "connected_account_id": "connected-account",
            "support_mailbox_id": str(mailbox_id),
            "original_message_id": "gmail-message",
            "thread_id": "gmail-thread",
            "support_email": "support@example.test",
        },
        triage={
            "email_delivery": {
                "connector_connection_id": str(connection_id),
                "connected_account_id": "connected-account",
                "support_mailbox_id": str(mailbox_id),
                "thread_id": "gmail-thread",
                "support_email": "support@example.test",
            }
        },
        resolution={
            "draft_response": "We have reviewed your request.",
            "review_status": "approved_for_manual_send",
            "email_send_status": "not_sent",
        },
    )

    connection = SimpleNamespace(
        id=connection_id,
        user_id=user_id,
        provider="gmail",
        purpose="support_inbound",
        status="connected",
        connected_account_id="connected-account",
        support_mailbox_id=mailbox_id,
        composio_user_id="composio-user",
        toolkit_slug="gmail",
    )

    mailbox = SimpleNamespace(
        id=mailbox_id,
        user_id=user_id,
        is_enabled=True,
        support_email="support@example.test",
    )

    return user_id, ticket, connection, mailbox


def test_approved_reply_sends_once_and_subsequent_call_is_idempotent(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    db = FakeDb(ticket, connection, mailbox)
    calls = []

    def fake_send(connection_arg, *, recipient, body, thread_id):
        calls.append((connection_arg.id, recipient, body, thread_id))
        return {"successful": True, "data": {"message_id": "sent-message"}}

    monkeypatch.setattr(service, "_send_gmail_thread_reply", fake_send)

    result = service.send_ticket_reply(
        db, ticket_id=ticket.id, user_id=user_id, automatic=False
    )

    assert result is ticket
    assert ticket.resolution["email_send_status"] == "sent"
    assert ticket.status == "awaiting_customer"
    assert len(calls) == 1
    assert calls[0][1:] == (
        "customer@example.test",
        "Hi,\n\nWe have reviewed your request.\n\nRegards,\nSupport Team",
        "gmail-thread",
    )

    db.scalar_calls = 0

    result = service.send_ticket_reply(
        db, ticket_id=ticket.id, user_id=user_id, automatic=False
    )

    assert result is ticket
    assert len(calls) == 1


def test_unapproved_ticket_cannot_send(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.status = "awaiting_review"
    db = FakeDb(ticket, connection, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail("Provider must not be called"),
    )

    with pytest.raises(PermissionError):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )


def test_ambiguous_send_outcome_is_not_retryable(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    db = FakeDb(ticket, connection, mailbox)

    def uncertain(*args, **kwargs):
        raise TimeoutError("provider timeout")

    monkeypatch.setattr(service, "_send_gmail_thread_reply", uncertain)

    with pytest.raises(service.TicketEmailSendError):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )

    assert ticket.resolution["email_send_status"] == "unknown"
    assert ticket.resolution["email_send_retryable"] is False


def test_automatic_reply_requires_explicit_safety_decision(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.status = "auto_reply_pending"
    ticket.resolution.update(
        {
            "auto_send_eligible": True,
            "requires_human_review": False,
        }
    )

    db = FakeDb(ticket, connection, mailbox)
    calls = []

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: (
            calls.append(kwargs) or {"successful": True, "data": {}}
        ),
    )

    service.send_ticket_reply(db, ticket_id=ticket.id, user_id=user_id, automatic=True)

    assert len(calls) == 1
    assert ticket.resolution["email_send_status"] == "sent"


def test_automatic_reply_is_blocked_when_human_review_is_required(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.status = "auto_reply_pending"
    ticket.resolution.update(
        {
            "auto_send_eligible": True,
            "requires_human_review": True,
        }
    )

    db = FakeDb(ticket, connection, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail("Provider must not be called"),
    )

    with pytest.raises(PermissionError):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=True
        )


def test_provider_rejection_is_persisted_as_retryable_failure(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    db = FakeDb(ticket, connection, mailbox)

    def rejected(*args, **kwargs):
        raise ValueError("Gmail rejected the reply: insufficient permissions")

    monkeypatch.setattr(service, "_send_gmail_thread_reply", rejected)

    with pytest.raises(
        service.TicketEmailSendError,
        match="insufficient permissions",
    ):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )

    assert ticket.resolution["email_send_status"] == "failed"
    assert ticket.resolution["email_send_retryable"] is True
    assert "insufficient permissions" in ticket.resolution["email_send_error"]


def test_composio_reply_discovers_gmail_toolkit_and_normalizes_sdk_response(monkeypatch):
    class ArgsSchema:
        model_fields = {
            "recipient_email": object(),
            "message_body": object(),
            "thread_id": object(),
            "user_id": object(),
        }

    class Tool:
        name = "GMAIL_REPLY_TO_THREAD"
        slug = "GMAIL_REPLY_TO_THREAD"
        args_schema = ArgsSchema()

    class Response:
        successful = True
        data = {"message_id": "provider-message-id"}
        error = None

    class Tools:
        def get(self, user_id, *, toolkits, limit):
            assert user_id == "composio-user"
            assert toolkits == ["gmail"]
            assert limit == 100
            return [Tool()]

        def execute(self, tool_slug, **kwargs):
            assert tool_slug == "GMAIL_REPLY_TO_THREAD"
            assert kwargs["arguments"] == {
                "recipient_email": "customer@example.test",
                "message_body": "A reviewed response.",
                "thread_id": "thread-123",
                "user_id": "me",
            }
            return Response()

    class Client:
        tools = Tools()

    connection = SimpleNamespace(
        composio_user_id="composio-user",
        connected_account_id="connected-account",
        toolkit_slug="gmail",
    )

    monkeypatch.setattr(service, "get_composio_client", lambda: Client())

    result = service._send_gmail_thread_reply(
        connection,
        recipient="customer@example.test",
        body="A reviewed response.",
        thread_id="thread-123",
    )

    assert result["successful"] is True
    assert result["data"]["message_id"] == "provider-message-id"


def test_reply_uses_source_metadata_as_canonical_delivery_metadata(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.triage = {}
    ticket.source_metadata["thread_id"] = "thread-from-source-metadata"

    db = FakeDb(ticket, connection, mailbox)
    calls = []

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda connection_arg, **kwargs: (
            calls.append(kwargs)
            or {"successful": True, "data": {"message_id": "sent-1"}}
        ),
    )

    service.send_ticket_reply(db, ticket_id=ticket.id, user_id=user_id, automatic=False)

    assert calls[0]["thread_id"] == "thread-from-source-metadata"


def test_reply_falls_back_to_legacy_triage_email_delivery(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.source_metadata = None

    db = FakeDb(ticket, connection, mailbox)
    calls = []

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda connection_arg, **kwargs: (
            calls.append(kwargs)
            or {"successful": True, "data": {"message_id": "sent-legacy"}}
        ),
    )

    service.send_ticket_reply(db, ticket_id=ticket.id, user_id=user_id, automatic=False)

    assert calls[0]["thread_id"] == "gmail-thread"


def test_missing_thread_id_blocks_send(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.source_metadata["thread_id"] = None
    ticket.triage = {}

    db = FakeDb(ticket, connection, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail("Provider must not be called"),
    )

    with pytest.raises(ValueError, match="thread and support mailbox"):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )


def test_missing_connection_reference_blocks_send(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.source_metadata["connector_connection_id"] = None
    ticket.triage = {}

    db = FakeDb(ticket, connection, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail("Provider must not be called"),
    )

    with pytest.raises(ValueError, match="thread and support mailbox"):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )


def test_disconnected_original_mailbox_blocks_send(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    db = FakeDb(ticket, None, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail("Provider must not be called"),
    )

    with pytest.raises(ValueError, match="no longer connected"):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )


def test_mailbox_owned_by_another_user_blocks_send(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    mailbox.user_id = uuid4()

    db = FakeDb(ticket, connection, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail("Provider must not be called"),
    )

    with pytest.raises(ValueError, match="configuration is unavailable"):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )


def test_mailbox_address_mismatch_blocks_send(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    mailbox.support_email = "different@example.test"

    db = FakeDb(ticket, connection, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail("Provider must not be called"),
    )

    with pytest.raises(ValueError, match="configuration is unavailable"):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=False
        )


def test_escalated_ticket_cannot_be_sent_automatically(monkeypatch):
    user_id, ticket, connection, mailbox = make_context()
    ticket.status = "escalated"
    ticket.resolution.update(
        {
            "auto_send_eligible": True,
            "requires_human_review": False,
        }
    )
    db = FakeDb(ticket, connection, mailbox)

    monkeypatch.setattr(
        service,
        "_send_gmail_thread_reply",
        lambda *args, **kwargs: pytest.fail(
            "Escalated tickets must never trigger automatic replies"
        ),
    )

    with pytest.raises(PermissionError, match="Automatic replies are paused"):
        service.send_ticket_reply(
            db, ticket_id=ticket.id, user_id=user_id, automatic=True
        )

    assert ticket.resolution["email_send_status"] == "not_sent"


@pytest.mark.parametrize("automatic", [False, True])
def test_webhook_reply_uses_callback_for_manual_and_automatic_delivery(monkeypatch, automatic):
    user_id = uuid4()
    ticket = SimpleNamespace(
        id=uuid4(),
        user_id=user_id,
        status="auto_reply_pending" if automatic else "approved_for_manual_send",
        source="webhook",
        customer_email="customer@example.test",
        subject="Refund policy question",
        source_metadata={
            "provider": "webhook",
            "external_ticket_id": "EXT-100",
            "callback_url": "https://customer.example.com/awc/reply",
        },
        triage={},
        resolution={
            "draft_response": "Eligible cancellations are reviewed under our refund policy.",
            "review_status": "automatic_send_pending" if automatic else "approved_for_manual_send",
            "email_send_status": "not_sent",
            "auto_send_eligible": automatic,
            "requires_human_review": not automatic,
        },
    )
    db = FakeDb(ticket, None, None)
    calls = []

    def fake_callback(url, payload, ticket_id):
        calls.append((url, payload, ticket_id))
        return {"status_code": 202}

    monkeypatch.setattr(service, "_validate_callback_target", lambda url: None)
    monkeypatch.setattr(service, "_send_api_callback", fake_callback)
    result = service.send_ticket_reply(
        db, ticket_id=ticket.id, user_id=user_id, automatic=automatic
    )

    assert result is ticket
    assert len(calls) == 1
    assert calls[0][0] == "https://customer.example.com/awc/reply"
    assert calls[0][1]["external_ticket_id"] == "EXT-100"
    assert calls[0][1]["response"] == (
        "Hi,\n\nEligible cancellations are reviewed under our refund policy."
        "\n\nRegards,\nSupport Team"
    )
    assert calls[0][2] == ticket.id
    assert ticket.resolution["email_send_status"] == "sent"
    assert ticket.status == "awaiting_customer"


def test_webhook_without_callback_cannot_send_even_after_approval(monkeypatch):
    user_id = uuid4()
    ticket = SimpleNamespace(
        id=uuid4(), user_id=user_id, status="approved_for_manual_send",
        source="webhook", customer_email="customer@example.test",
        subject="Question", source_metadata={"external_ticket_id": "EXT-101"},
        triage={}, resolution={
            "draft_response": "Approved response", "review_status": "approved_for_manual_send",
            "email_send_status": "not_sent",
        },
    )
    db = FakeDb(ticket, None, None)
    monkeypatch.setattr(service, "_send_api_callback", lambda *a, **k: pytest.fail("must not send"))
    with pytest.raises(ValueError, match="no callback URL"):
        service.send_ticket_reply(db, ticket_id=ticket.id, user_id=user_id, automatic=False)