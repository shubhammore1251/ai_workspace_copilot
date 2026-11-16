from scripts.import_support_tickets import _ticket_payload, _priority


def test_ecommerce_row_maps_to_canonical_webhook_payload():
    payload = _ticket_payload(
        {
            "Complaint": "Payment failed but my card was charged.",
            "Category": "Payments",
            "Urgency": "Immediate",
            "target": "Payments | Immediate",
        },
        "ecommerce",
        1,
    )
    assert payload is not None
    assert payload["source"] == "dataset"
    assert payload["subject"].startswith("Payment failed")
    assert payload["body"] == "Payment failed but my card was charged."
    assert payload["category"] == "Payments"
    assert payload["priority"] == "urgent"
    assert payload["customer_email"] is None


def test_dataset_external_id_is_stable_and_namespaced():
    row = {"subject": "Can't log in", "body": "I cannot log in to my account."}
    first = _ticket_payload(row, "kaggle", 4)
    second = _ticket_payload(row, "kaggle", 4)
    other_dataset = _ticket_payload(row, "ecommerce", 4)
    assert first["external_ticket_id"] == second["external_ticket_id"]
    assert first["external_ticket_id"] != other_dataset["external_ticket_id"]


def test_kaggle_style_fields_and_priority_normalization():
    payload = _ticket_payload(
        {
            "subject": "Refund not received",
            "body": "My refund has not arrived after two weeks.",
            "queue": "Billing",
            "priority": "high",
            "answer": "The refund was processed.",
            "language": "en",
        },
        "kaggle",
        2,
    )
    assert payload["category"] == "Billing"
    assert payload["priority"] == "high"


def test_priority_mapping_is_bounded_to_supported_values():
    assert _priority("Immediate") == "urgent"
    assert _priority("Critical") == "urgent"
    assert _priority("High") == "high"
    assert _priority("Medium") == "normal"
    assert _priority("Low") == "normal"
