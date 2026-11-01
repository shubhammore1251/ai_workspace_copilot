from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api import tickets as tickets_api
from app.services import ticket_email_service, ticket_workflow_service


class FakeDb:
    def __init__(self, ticket):
        self.ticket = ticket
        self.commits = 0

    def scalar(self, statement):
        return self.ticket

    def commit(self):
        self.commits += 1

    def refresh(self, instance):
        return None


def test_approve_returns_gateway_error_when_email_delivery_fails(monkeypatch):
    user_id = uuid4()
    ticket = SimpleNamespace(
        id=uuid4(),
        user_id=user_id,
        resolution={"draft_response": "Reviewed response"},
        status="awaiting_review",
    )
    db = FakeDb(ticket)
    user = SimpleNamespace(id=user_id)

    monkeypatch.setattr(
        ticket_workflow_service,
        "record_review_outcome",
        lambda db_arg, ticket_arg, decision: None,
    )

    def failed_send(*args, **kwargs):
        raise ticket_email_service.TicketEmailSendError(
            "Gmail rejected the reply: insufficient permissions"
        )

    monkeypatch.setattr(ticket_email_service, "send_ticket_reply", failed_send)

    with pytest.raises(HTTPException) as error:
        tickets_api.review_ticket(
            ticket_id=ticket.id,
            decision="approve",
            db=db,
            user=user,
            draft_response=None,
        )

    assert error.value.status_code == 502
    assert "insufficient permissions" in error.value.detail
    assert ticket.status == "approved_for_manual_send"
    assert ticket.resolution["review_status"] == "approved_for_manual_send"


def test_repeated_approval_after_successful_send_is_a_noop(monkeypatch):
    user_id = uuid4()
    original_resolution = {
        "draft_response": "Reviewed response",
        "review_status": "approved_for_manual_send",
        "review_decision": "approve",
        "email_send_status": "sent",
    }
    ticket = SimpleNamespace(
        id=uuid4(),
        user_id=user_id,
        resolution=dict(original_resolution),
        status="awaiting_customer",
    )
    db = FakeDb(ticket)
    user = SimpleNamespace(id=user_id)

    monkeypatch.setattr(
        ticket_email_service,
        "send_ticket_reply",
        lambda *args, **kwargs: pytest.fail("A sent email must not be sent again"),
    )

    result = tickets_api.review_ticket(
        ticket_id=ticket.id,
        decision="approve",
        db=db,
        user=user,
        draft_response=None,
    )

    assert result is ticket
    assert ticket.status == "awaiting_customer"
    assert ticket.resolution == original_resolution
    assert db.commits == 0


def test_approval_is_blocked_when_previous_send_outcome_is_unknown():
    user_id = uuid4()
    ticket = SimpleNamespace(
        id=uuid4(),
        user_id=user_id,
        resolution={
            "draft_response": "Reviewed response",
            "email_send_status": "unknown",
        },
        status="approved_for_manual_send",
    )
    db = FakeDb(ticket)
    user = SimpleNamespace(id=user_id)

    with pytest.raises(HTTPException) as error:
        tickets_api.review_ticket(
            ticket_id=ticket.id,
            decision="approve",
            db=db,
            user=user,
            draft_response=None,
        )

    assert error.value.status_code == 409
    assert "outcome is uncertain" in error.value.detail
