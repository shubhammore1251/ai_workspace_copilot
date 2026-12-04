import pytest

from app.services.customer_response_quality import (
    customer_response_quality_issues,
    safe_customer_response_fallback,
)


def test_rejects_bullet_policy_summary():
    response = (
        "Here is the refund policy:\n"
        "- Full refund before preparation.\n"
        "- Partial refund after preparation."
    )
    assert customer_response_quality_issues(response)


def test_rejects_supervisor_approval_leak():
    response = "Refund eligibility depends on the order stage. Supervisor approval is required."
    assert customer_response_quality_issues(response)


def test_rejects_internal_policy_identifiers():
    assert customer_response_quality_issues(
        "Your refund follows policy CK-POL-SUP-002."
    )


def test_rejects_overlong_response():
    assert customer_response_quality_issues("x" * 1201)


def test_accepts_concise_customer_reply():
    response = (
        "Hi,\n\nPlease share your order ID so we can check your refund options.\n\n"
        "Regards,\nSupport Team"
    )
    assert customer_response_quality_issues(response) == []


@pytest.mark.parametrize(
    ("subject", "body", "expected"),
    [
        ("Refund policy", "Please explain refund timelines", "order ID"),
        ("Payment issue", "Money was deducted", "transaction reference"),
        ("Delivery status", "Where is my order?", "order ID"),
    ],
)
def test_safe_fallback_asks_for_one_relevant_identifier(subject, body, expected):
    response = safe_customer_response_fallback(
        {"ticket": {"subject": subject, "body": body}}
    )
    assert expected in response
    assert len(response) <= 600
    assert response.startswith("Hi,")
    assert response.endswith("Regards,\nSupport Team")


def test_safe_fallback_uses_workspace_company_name():
    response = safe_customer_response_fallback(
        {"ticket": {"subject": "Refund", "body": "Please explain refund policy"}},
        company_name="CooperSpace",
    )
    assert response.endswith("Regards,\nCooperSpace Support Team")


def test_rejects_generic_review_message_when_refund_policy_and_timeline_are_retrieved():
    response = (
        "Hi,\\n\\nThanks for contacting support. A support specialist will review the details and follow up.\\n\\n"
        "Regards,\\nCooperSpace Support Team"
    )
    issues = customer_response_quality_issues(
        response,
        customer_message="Could you explain your refund policy and the applicable refund timelines?",
        knowledge_evidence=[
            {"content": "Eligible refunds are processed within 5 to 7 business days."}
        ],
    )
    assert issues
    assert "answer both" in issues[0]


def test_accepts_short_policy_answer_when_it_covers_rule_and_timeline():
    response = (
        "Hi,\\n\\nEligible refunds are processed within 5 to 7 business days.\\n\\n"
        "Regards,\\nCooperSpace Support Team"
    )
    assert (
        customer_response_quality_issues(
            response,
            customer_message="Could you explain your refund policy and the applicable refund timelines?",
            knowledge_evidence=[
                {
                    "content": "Eligible refunds are processed within 5 to 7 business days."
                }
            ],
        )
        == []
    )


def test_accepts_ticket_specific_order_identifier_without_requesting_it_again():
    response = (
        "Hi,\\n\\nFor order ORD-1024, eligible refunds are processed within 5 to 7 business days.\\n\\n"
        "Regards,\\nCooperSpace Support Team"
    )
    assert customer_response_quality_issues(response) == []
