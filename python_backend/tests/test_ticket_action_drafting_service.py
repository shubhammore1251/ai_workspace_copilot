from app.services.ticket_action_drafting_service import (
    build_ticket_action_draft,
    structure_ticket_action_draft,
)


def test_hubspot_create_ticket_draft_separates_short_subject_and_description():
    _, instructions = build_ticket_action_draft(
        {"action": "hubspot_create_ticket", "additional_instructions": ""}
    )
    assert "maximum 120 characters" in instructions
    result = structure_ticket_action_draft(
        "hubspot_create_ticket",
        "Subject: Login authentication failure\n"
        "Description: Customer cannot log in after password reset. "
        "Investigate recent authentication failures.",
    )
    assert result == {
        "action": "hubspot_create_ticket",
        "subject": "Login authentication failure",
        "description": (
            "Customer cannot log in after password reset. "
            "Investigate recent authentication failures."
        ),
    }


def test_hubspot_create_ticket_draft_does_not_put_description_in_subject():
    result = structure_ticket_action_draft(
        "hubspot_create_ticket",
        "Subject: URGENT: Login issue\n"
        "Description: " + ("Detailed issue context. " * 30),
    )
    assert result["subject"] == "URGENT: Login issue"
    assert len(result["subject"]) < 120
    assert result["description"].startswith("Detailed issue context.")


def test_gmail_draft_is_returned_as_separate_fields():
    result = structure_ticket_action_draft(
        "gmail_send_email",
        "Subject: Account access update\nBody: Hello, we are investigating.",
    )
    assert result["subject"] == "Account access update"
    assert result["body"] == "Hello, we are investigating."
