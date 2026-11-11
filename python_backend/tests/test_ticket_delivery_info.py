from types import SimpleNamespace
from uuid import uuid4
from datetime import datetime, timezone

from app.schemas.tickets import TicketResponse


def make_ticket(source: str, metadata: dict | None, status: str = "not_sent"):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uuid4(),
        customer_email="customer@example.com",
        subject="Test ticket",
        body="A test customer message.",
        source=source,
        status="triaged",
        category="general",
        priority="normal",
        triage={},
        resolution={"email_send_status": status},
        source_metadata=metadata,
        duplicate_of=None,
        created_at=now,
        updated_at=now,
    )


def test_webhook_ticket_exposes_callback_route_without_callback_url():
    response = TicketResponse.model_validate(
        make_ticket("webhook", {"callback_url": "https://example.com/reply"}, "sent")
    )
    payload = response.model_dump(mode="json")

    assert payload["delivery"]["channel"] == "webhook_callback"
    assert payload["delivery"]["available"] is True
    assert payload["delivery"]["label"] == "Webhook callback"
    assert payload["delivery"]["status"] == "sent"
    assert "callback_url" not in str(payload)
    assert "source_metadata" not in payload


def test_webhook_without_callback_is_not_sendable():
    response = TicketResponse.model_validate(make_ticket("webhook", None))

    assert response.delivery.channel == "unconfigured"
    assert response.delivery.available is False
    assert "configured" in response.delivery.description.lower()


def test_email_ticket_requires_original_thread_and_mailbox_metadata():
    metadata = {
        "thread_id": "thread-1",
        "connector_connection_id": str(uuid4()),
        "connected_account_id": "account-1",
        "support_email": "support@example.com",
    }
    response = TicketResponse.model_validate(make_ticket("email", metadata))

    assert response.delivery.channel == "gmail_thread"
    assert response.delivery.available is True
    assert (
        "original support email conversation" in response.delivery.description.lower()
    )


def test_other_sources_do_not_claim_an_unimplemented_delivery_route():
    response = TicketResponse.model_validate(
        make_ticket("slack", {"provider": "slack"})
    )

    assert response.delivery.channel == "unconfigured"
    assert response.delivery.available is False


def test_hubspot_ticket_explains_internal_note_alternative():
    response = TicketResponse.model_validate(
        make_ticket("hubspot", {"provider": "hubspot", "external_ticket_id": "123"})
    )

    assert response.delivery.channel == "unconfigured"
    assert response.delivery.available is False
    assert response.delivery.label == "No customer conversation linked"
    assert "internal note" in response.delivery.description.lower()
