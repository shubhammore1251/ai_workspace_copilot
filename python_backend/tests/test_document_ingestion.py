from app.services.ticket_ingestion import classify_ticket, _norm


def test_urgent_security_ticket_is_triaged_for_escalation():
    result = classify_ticket(
        "Possible account takeover",
        "We detected a security incident and suspect an account takeover.",
    )
    assert result["priority"] == "urgent"
    assert result["routing_recommendation"] == "security"
    assert result["recommended_action"] == "escalate"
    assert result["requires_human_review"] is True


def test_billing_ticket_identifies_missing_transaction_reference():
    result = classify_ticket("Payment refund", "I was charged twice for my subscription.")
    assert result["category"] == "billing"
    assert "invoice_or_transaction_reference" in result["missing_information"]
    assert result["recommended_action"] == "escalate"


def test_normalization_is_stable_for_duplicate_detection():
    assert _norm("Login FAILED!! 2026") == "login failed 2026"
