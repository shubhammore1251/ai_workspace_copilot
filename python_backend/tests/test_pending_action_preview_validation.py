import pytest

from app.services.pending_action_service import _approval_payload_error


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        (
            "GMAIL_SEND_EMAIL",
            {"recipient_email": "customer@example.com", "subject": "Update", "body": "We fixed it."},
        ),
        ("SLACK_CHAT_POST_MESSAGE", {"channel_id": "C123", "text": "Deployment completed."}),
        ("HUBSPOT_CREATE_NOTE", {"hs_note_body": "Customer contacted; awaiting response."}),
        ("HUBSPOT_CREATE_TICKET", {"properties": {"subject": "Login issue"}}),
        ("HUBSPOT_UPDATE_TICKET", {"ticket_id": "123", "properties": {"hs_ticket_priority": "HIGH"}}),
    ],
)
def test_complete_write_payloads_can_be_approved(tool_name, arguments):
    assert _approval_payload_error(tool_name, arguments) is None


@pytest.mark.parametrize(
    ("tool_name", "arguments", "expected"),
    [
        (
            "GMAIL_SEND_EMAIL",
            {"recipient_email": "customer@example.com", "subject": "", "body": "Hello"},
            "subject is missing",
        ),
        (
            "SLACK_CHAT_POST_MESSAGE",
            {"channel_id": "C123", "text": ""},
            "message content is missing",
        ),
        (
            "HUBSPOT_CREATE_NOTE",
            {"hs_note_body": "  "},
            "internal note content is missing",
        ),
        (
            "GMAIL_SEND_DRAFT",
            {"draft_id": "draft-123"},
            "draft content was not included",
        ),
    ],
)
def test_incomplete_write_payloads_are_rejected(tool_name, arguments, expected):
    error = _approval_payload_error(tool_name, arguments)
    assert error is not None
    assert expected in error



@pytest.mark.parametrize("placeholder", [":", "Subject:", "   ", "...", "N/A"])
def test_gmail_send_rejects_placeholder_subject_or_body(placeholder):
    subject_error = _approval_payload_error(
        "GMAIL_SEND_EMAIL",
        {
            "recipient_email": "customer@example.com",
            "subject": placeholder,
            "body": "A meaningful body",
        },
    )
    body_error = _approval_payload_error(
        "GMAIL_SEND_EMAIL",
        {
            "recipient_email": "customer@example.com",
            "subject": "A meaningful subject",
            "body": placeholder,
        },
    )
    assert subject_error is not None and "subject is missing" in subject_error
    assert body_error is not None and "body is missing" in body_error
