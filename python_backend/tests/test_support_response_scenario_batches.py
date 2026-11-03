"""Regression scenarios for webhook ticket intent and support-response preparation.

Run one batch at a time:
    pytest -q tests/test_support_response_scenario_batches.py -k batch_1
    pytest -q tests/test_support_response_scenario_batches.py -k batch_2
    pytest -q tests/test_support_response_scenario_batches.py -k batch_3

These tests exercise the webhook payload contract and deterministic pre-LLM decisions.
They deliberately do not call paid LLM or external integration APIs.
"""
from __future__ import annotations

import pytest

from app.schemas.integrations import WebhookTicketPayload
from app.services.ticket_ingestion import classify_ticket


SCENARIOS = [
    # Batch 1: general policy questions must not be blocked by missing order IDs.
    pytest.param(
        "EXT-POL-001", "Refund policy and timelines",
        "Could you explain your refund policy and the applicable refund timelines?",
        False, "billing", id="batch_1_refund_policy_timeline",
    ),
    pytest.param(
        "EXT-POL-002", "How long do refunds take?",
        "How long does a refund usually take after an eligible cancellation?",
        False, "billing", id="batch_1_refund_timing",
    ),
    pytest.param(
        "EXT-POL-003", "Return policy",
        "Could you explain your return policy and when a returned item becomes eligible for a refund?",
        False, "billing", id="batch_1_return_policy",
    ),
    pytest.param(
        "EXT-POL-004", "Subscription cancellation policy",
        "What is your subscription cancellation policy, and when does the cancellation take effect?",
        False, "billing", id="batch_1_subscription_policy",
    ),
    pytest.param(
        "EXT-POL-005", "Warranty coverage",
        "Can you explain your warranty policy and how long a warranty claim normally takes?",
        False, "other", id="batch_1_warranty_policy",
    ),
    # Batch 2: identifiers must be recognized and retained for read-only lookup.
    pytest.param(
        "EXT-PAY-006", "Payment deducted, order not confirmed",
        "I paid ₹1,499 but no order was confirmed. Payment reference: TXN123456. Please check.",
        False, "billing", id="batch_2_payment_reference",
    ),
    pytest.param(
        "EXT-PAY-007", "Transaction pending",
        "My transaction ID is TXN778899. The amount was debited but the merchant says unpaid.",
        False, "billing", id="batch_2_transaction_id",
    ),
    pytest.param(
        "EXT-PAY-008", "Payment status",
        "Please check payment reference PAY-998877. The payment is still showing as pending.",
        False, "billing", id="batch_2_payment_ref_hyphenated",
    ),
    pytest.param(
        "EXT-ORD-009", "Refund for order",
        "Please check the refund for order ID ORD-445566. I cancelled this order yesterday.",
        False, "billing", id="batch_2_order_id",
    ),
    pytest.param(
        "EXT-BIL-010", "Invoice correction",
        "Invoice INV-2026-778 has the wrong billing address. Please help me correct it.",
        False, "billing", id="batch_2_invoice_reference",
    ),
    # Batch 3: genuine case-specific requests without identifiers should ask for one.
    pytest.param(
        "EXT-MIS-011", "Where is my refund?",
        "My order was cancelled last week, but I still have not received my refund. Please check.",
        True, "billing", id="batch_3_refund_status_missing_id",
    ),
    pytest.param(
        "EXT-MIS-012", "Payment deducted",
        "The amount was deducted from my bank account, but the payment failed on your website. Please help.",
        True, "billing", id="batch_3_payment_missing_reference",
    ),
    pytest.param(
        "EXT-MIS-013", "Order not delivered",
        "My order has not arrived and the tracking page is not updating. Can you check this?",
        False, "shipping", id="batch_3_shipping_issue",
    ),
    pytest.param(
        "EXT-MIS-014", "Account locked",
        "I am locked out of my account after several login attempts. Please help me regain access.",
        False, "account_access", id="batch_3_account_access",
    ),
    pytest.param(
        "EXT-MIS-015", "Duplicate charge",
        "I was charged twice for the same purchase, but I cannot find a transaction reference. Please investigate.",
        True, "billing", id="batch_3_duplicate_charge_missing_reference",
    ),
]


@pytest.mark.parametrize(
    "external_id,subject,body,expects_missing_reference,expected_category",
    SCENARIOS,
)
def test_webhook_scenario_payload_and_triage_decision(
    external_id,
    subject,
    body,
    expects_missing_reference,
    expected_category,
):
    payload = WebhookTicketPayload.model_validate(
        {
            "external_ticket_id": external_id,
            "customer_email": "scenario.customer@example.com",
            "subject": subject,
            "body": body,
            "source": "webhook",
            "callback_url": "https://callbacks.example.com/ticket-response",
        }
    )

    triage = classify_ticket(payload.subject, payload.body)

    assert triage["category"] == expected_category
    assert ("invoice_or_transaction_reference" in triage["missing_information"]) is expects_missing_reference


@pytest.mark.parametrize(
    "external_id,subject,body,expects_missing_reference,expected_category",
    SCENARIOS[:5],
)
def test_batch_1_general_policy_questions_are_answerable_without_order_ids(
    external_id, subject, body, expects_missing_reference, expected_category
):
    triage = classify_ticket(subject, body)
    assert "invoice_or_transaction_reference" not in triage["missing_information"]


@pytest.mark.parametrize(
    "external_id,subject,body,expects_missing_reference,expected_category",
    SCENARIOS[5:10],
)
def test_batch_2_customer_identifiers_do_not_trigger_false_missing_information(
    external_id, subject, body, expects_missing_reference, expected_category
):
    triage = classify_ticket(subject, body)
    assert "invoice_or_transaction_reference" not in triage["missing_information"]


@pytest.mark.parametrize(
    "external_id,subject,body,expects_missing_reference,expected_category",
    SCENARIOS[10:],
)
def test_batch_3_case_specific_billing_requests_require_identifiers_when_absent(
    external_id, subject, body, expects_missing_reference, expected_category
):
    triage = classify_ticket(subject, body)
    if expects_missing_reference:
        assert "invoice_or_transaction_reference" in triage["missing_information"]
    else:
        assert "invoice_or_transaction_reference" not in triage["missing_information"]

