from app.services.ticket_contract import normalize_ticket_fields


def test_ticket_contract_normalizes_common_fields_and_defaults():
    result = normalize_ticket_fields(
        subject="  Payment   failed  ",
        body="  My payment was declined and I need assistance.  ",
        category="  Billing  ",
        priority="HIGH",
    )
    assert result["subject"] == "Payment failed"
    assert result["body"] == "My payment was declined and I need assistance."
    assert result["category"] == "Billing"
    assert result["priority"] == "high"
    assert isinstance(result["triage"], dict)


def test_ticket_contract_falls_back_to_deterministic_triage():
    result = normalize_ticket_fields(
        subject="Unable to access account",
        body="I cannot log in and need help resetting access.",
        category=None,
        priority=None,
    )
    assert result["category"]
    assert result["priority"] in {"normal", "high", "urgent"}


def test_ticket_contract_rejects_unknown_priority_by_falling_back():
    result = normalize_ticket_fields(
        subject="Question about my order",
        body="I need help understanding the status of my order.",
        priority="immediate",
    )
    assert result["priority"] in {"normal", "high", "urgent"}
