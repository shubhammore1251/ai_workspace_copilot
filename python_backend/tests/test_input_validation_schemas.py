import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest
from app.schemas.connectors import ConnectRequest, SupportMailboxCreate, SupportMailboxUpdate
from app.schemas.integrations import IntegrationCredentialCreate


def valid_registration(**overrides):
    payload = {
        "full_name": "Shubham Kumar",
        "email": "shubham@example.com",
        "password": "long-enough-password",
        "workspace_name": "Workspace",
    }
    payload.update(overrides)
    return payload


def test_registration_trims_required_names():
    payload = RegisterRequest(**valid_registration(full_name="  Shubham Kumar  ", workspace_name="  Workspace  "))
    assert payload.full_name == "Shubham Kumar"
    assert payload.workspace_name == "Workspace"


@pytest.mark.parametrize("field", ["full_name", "workspace_name"])
@pytest.mark.parametrize("value", ["", " ", "   ", "a"])
def test_registration_rejects_blank_or_too_short_names(field, value):
    with pytest.raises(ValidationError):
        RegisterRequest(**valid_registration(**{field: value}))


def test_registration_requires_at_least_twelve_password_characters():
    with pytest.raises(ValidationError):
        RegisterRequest(**valid_registration(password="12345678"))


def test_registration_accepts_twelve_character_password():
    assert RegisterRequest(**valid_registration(password="123456789012")).password == "123456789012"


def test_support_mailbox_trims_and_validates_email():
    payload = SupportMailboxCreate(support_email="  support@example.com  ")
    assert str(payload.support_email) == "support@example.com"


@pytest.mark.parametrize("email", ["", " ", "not-an-email", "user@", "user@example"])
def test_support_mailbox_rejects_invalid_email(email):
    with pytest.raises(ValidationError):
        SupportMailboxCreate(support_email=email)


def test_support_mailbox_update_rejects_invalid_email():
    with pytest.raises(ValidationError):
        SupportMailboxUpdate(support_email="bad-email")


@pytest.mark.parametrize("name", ["", " ", "   ", "a"])
def test_credential_name_rejects_blank_or_too_short_values(name):
    with pytest.raises(ValidationError):
        IntegrationCredentialCreate(name=name)


def test_credential_name_is_trimmed():
    assert IntegrationCredentialCreate(name="  Production webhook  ").name == "Production webhook"


@pytest.mark.parametrize("name", ["", " ", "   ", "a"])
def test_connection_display_name_rejects_blank_or_too_short_values(name):
    with pytest.raises(ValidationError):
        ConnectRequest(display_name=name)


def test_connection_display_name_is_trimmed():
    assert ConnectRequest(display_name="  Primary Gmail  ").display_name == "Primary Gmail"


@pytest.mark.parametrize(
    "field,value",
    [
        ("full_name", "Shubham More<script>alert(1)</script>"),
        ("workspace_name", "nbasweeps<img src=x onerror=alert(1)>"),
    ],
)
def test_registration_rejects_html_markup(field, value):
    with pytest.raises(ValidationError):
        RegisterRequest(**valid_registration(**{field: value}))


def test_registration_accepts_legitimate_punctuation_and_unicode():
    payload = RegisterRequest(
        **valid_registration(
            full_name="Shubham O'Neil-Sharma",
            workspace_name="R&D (India) – Workspace",
        )
    )
    assert payload.full_name == "Shubham O'Neil-Sharma"
    assert payload.workspace_name == "R&D (India) – Workspace"

def test_webhook_ticket_source_accepts_dataset_and_rejects_arbitrary_values():
    from pydantic import ValidationError
    from app.schemas.integrations import WebhookTicketPayload

    base = {
        "external_ticket_id": "dataset-ticket-1",
        "subject": "Payment issue",
        "body": "My payment failed and I need help.",
    }
    assert WebhookTicketPayload(**base, source="dataset").source == "dataset"
    assert WebhookTicketPayload(**base, source="api").source == "api"
    try:
        WebhookTicketPayload(**base, source="admin_override")
    except ValidationError:
        pass
    else:
        raise AssertionError("Unsupported integration source should be rejected")
