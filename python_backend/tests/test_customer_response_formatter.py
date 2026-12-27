import pytest

from app.services.customer_response_formatter import (
    CustomerResponseValidationError,
    format_customer_response,
)


def test_adds_required_greeting_and_company_signoff():
    result = format_customer_response(
        "Refund eligibility depends on the order stage.",
        company_name="CraveKart",
    )
    assert result == (
        "Hi,\n\nRefund eligibility depends on the order stage."
        "\n\nRegards,\nCraveKart Support Team"
    )


def test_formatting_is_idempotent_and_does_not_duplicate_greeting():
    original = (
        "Hi,\n\nWe can help with your request.\n\nRegards,\nCraveKart Support Team"
    )
    assert format_customer_response(original) == original


def test_rejects_internal_approval_details():
    with pytest.raises(CustomerResponseValidationError):
        format_customer_response("Supervisor approval required for this refund.")


def test_rejects_empty_response():
    with pytest.raises(CustomerResponseValidationError):
        format_customer_response("  ")


def test_rejects_overlong_response():
    with pytest.raises(CustomerResponseValidationError):
        format_customer_response("x" * 3001)


def test_removes_model_heading_and_markdown_fence():
    result = format_customer_response("```text\nResponse: We can help you.\n```")
    assert result.startswith("Hi,\n\nWe can help you.")
    assert result.endswith("Regards,\nSupport Team")


@pytest.mark.parametrize(
    "draft",
    [
        "Hi Priya, I'm sorry about the export.",
        "Hi,\n\nHi Priya, I'm sorry about the export.",
        "Hello Priya,\n\nI'm sorry about the export.",
    ],
)
def test_keeps_a_single_greeting_with_the_customer_name(draft):
    result = format_customer_response(draft)
    assert result.startswith("Hi Priya,\n\nI'm sorry about the export.")
    assert format_customer_response(result) == result
