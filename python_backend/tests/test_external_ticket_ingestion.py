from app.services.external_ticket_ingestion import email_qualifies_for_support


def test_support_email_with_specific_problem_is_accepted():
    accepted, reason = email_qualifies_for_support(
        "Unable to log in to my account",
        "Hello support, I cannot log in after resetting my password. Please help me restore access.",
        "customer@example.com",
    )
    assert accepted is True
    assert reason == "support_intent_detected"


def test_promotional_email_is_rejected():
    accepted, reason = email_qualifies_for_support(
        "Limited time offer",
        "Our promotional offer is available today. Buy now and save more on this marketing campaign.",
        "offers@example.com",
    )
    assert accepted is False
    assert reason == "automated_or_promotional_email"


def test_low_information_email_is_rejected():
    accepted, reason = email_qualifies_for_support("Hello", "Hi there", "person@example.com")
    assert accepted is False
    assert reason in {"body_too_short", "empty_or_low_quality_subject"}
