from __future__ import annotations

import re
from typing import Any

from app.services.customer_response_formatter import format_customer_response


_INTERNAL_RESPONSE_PATTERNS = (
    re.compile(r"\b(?:supervisor|manager)\s+approval\b", re.IGNORECASE),
    re.compile(r"\bapproval\s+(?:is\s+)?required\b", re.IGNORECASE),
    re.compile(
        r"\b(?:internal|staff-only)\s+(?:policy|procedure|workflow|process)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:escalation procedure|escalation matrix|triage score|policy code)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:up to\s+)?\d+%\s+(?:of\s+)?(?:the\s+)?(?:item|order)\s+value\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bCK-[A-Z0-9-]+\b", re.IGNORECASE),
    re.compile(
        r"\b(?:auto[- ]approval|auto[- ]approved|prior claims?|claims? in the preceding|manual review)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:we(?: are|\u2019re|\'re) initiating|refund in progress|refund has been initiated|we have issued|we\u2019ve issued|we\'ve issued)\b",
        re.IGNORECASE,
    ),
)


def customer_response_quality_issues(
    value: str,
    *,
    max_characters: int = 1200,
    customer_message: str = "",
    knowledge_evidence: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Reject unsafe/verbose drafts and clarification-only answers when evidence is sufficient."""
    text = str(value or "").strip()
    if not text:
        return ["The response is empty."]
    if len(text) > max_characters:
        return [f"The complete response exceeds {max_characters} characters."]

    for pattern in _INTERNAL_RESPONSE_PATTERNS:
        if pattern.search(text):
            return [
                "The response exposes internal approval, policy, or operational details."
            ]

    body = re.sub(
        r"^\s*(?:hi|hello|dear customer)[,!]?\s*", "", text, flags=re.IGNORECASE
    )
    body = re.sub(
        r"\s*(?:regards|kind regards|best regards|sincerely)[,!]?\s*.*$",
        "",
        body,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()

    if re.search(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+", body):
        return [
            "The response is formatted as a list instead of a direct customer reply."
        ]
    if re.search(r"(?m)^\s*[A-Z][^\n]{1,65}:\s*$", body):
        return [
            "The response contains section headings instead of a direct customer reply."
        ]

    # Do not impose a blanket sentence-count limit. Complex payment/order cases may
    # need additional sentences to explain verified findings and safe next steps.
    # The hard character limit and factual/safety checks below remain authoritative.

    # A generic clarification must not replace an answer when retrieved evidence already
    # contains the policy and timeline the customer explicitly requested.
    question = str(customer_message or "").lower()
    evidence_text = " ".join(
        str(item.get("content", item.get("text", "")))
        for item in (knowledge_evidence or [])
        if isinstance(item, dict)
    ).lower()
    asks_policy_and_timeline = (
        any(term in question for term in ("refund", "cancellation", "cancel"))
        and any(term in question for term in ("policy", "explain", "how"))
        and any(term in question for term in ("timeline", "when", "how long"))
    )
    evidence_has_refund_rule = any(
        term in evidence_text
        for term in ("refund", "refundable", "refund eligibility", "refunds are")
    )
    evidence_has_timeline = any(
        term in evidence_text
        for term in (
            "business days",
            "working days",
            "calendar days",
            "processing time",
            "processing period",
            "within ",
            "takes ",
            "timeline",
        )
    )
    response_lower = body.lower()
    response_answers_rule = any(
        term in response_lower
        for term in ("refund", "eligible", "eligibility", "cancel")
    )
    response_answers_timeline = any(
        term in response_lower
        for term in (
            "business days",
            "working days",
            "calendar days",
            "processing time",
            "processing period",
            "within ",
            "takes ",
            "timeline",
        )
    )
    clarification_only = any(
        phrase in response_lower
        for phrase in (
            "please share your order id",
            "provide your order id",
            "send your order id",
            "a support specialist will review",
        )
    )
    if (
        asks_policy_and_timeline
        and evidence_has_refund_rule
        and evidence_has_timeline
        and (
            clarification_only
            or not (response_answers_rule and response_answers_timeline)
        )
    ):
        return [
            "The customer asked for refund policy and its timeline; answer both from the retrieved evidence before asking a follow-up."
        ]
    return []


def safe_customer_response_fallback(
    context: dict[str, Any],
    *,
    company_name: str = "Support",
) -> str:
    """Return a neutral clarification when the generated response fails validation."""
    ticket = context.get("ticket") or {}
    raw_message = f"{ticket.get('subject', '')} {ticket.get('body', '')}"
    message = raw_message.lower()
    transaction_match = re.search(
        r"\b(?:payment\s*(?:id|reference)|transaction\s*(?:id|reference))\s*[:#-]?\s*([A-Z0-9][A-Z0-9_-]{3,})",
        raw_message,
        flags=re.IGNORECASE,
    )
    order_match = re.search(
        r"\border\s*(?:id|number|no\.?)\s*[:#-]?\s*([A-Z0-9][A-Z0-9_-]{3,})",
        raw_message,
        flags=re.IGNORECASE,
    )
    # Incident and service-access reports need a contextual acknowledgement, not
    # a generic request for more information or technical troubleshooting.
    incident_terms = (
        "unable to log in",
        "unable to login",
        "can't log in",
        "cannot log in",
        "login api",
        "sign in",
        "sign-in",
        "production application",
        "multiple customers",
        "service is down",
        "app is down",
        "application is unavailable",
    )
    if any(term in message for term in incident_terms):
        if any(term in message for term in ("login", "log in", "sign in", "sign-in")):
            body = (
                "We’re sorry you’re having trouble signing in to Crave Cart. "
                "We understand this may be affecting your ability to access the service, "
                "and our support team will review the issue. If you can, please share "
                "the approximate time you first noticed the problem and the message "
                "shown on your screen."
            )
        else:
            body = (
                "Thank you for reporting this issue. We understand that the problem may "
                "be affecting multiple customers and disrupting their use of Crave Cart. "
                "Our support team will review the details and follow up with verified "
                "information. If you can, please share when you first noticed the issue."
            )
    elif transaction_match and any(
        term in message
        for term in ("payment", "charged", "deducted", "transaction", "refund")
    ):
        reference = transaction_match.group(1)
        body = (
            f"We have your transaction reference {reference}, but we could not verify the live "
            "payment or order status through the available connected systems. "
            "Please share the order ID if one was generated; otherwise, you do not need to repeat the transaction reference."
        )
    elif order_match and any(
        term in message for term in ("refund", "cancel", "cancellation", "order")
    ):
        body = (
            f"We have your order ID {order_match.group(1)}, but could not verify its live status "
            "through the available connected systems. Our team will need to review the order details before confirming the next step."
        )
    elif any(term in message for term in ("refund", "cancel", "cancellation")):
        body = "Please share your order ID so we can check the applicable refund options and timeline for your order."
    elif any(
        term in message for term in ("payment", "charged", "deducted", "transaction")
    ):
        body = "Please share your transaction reference so we can check the payment status and help resolve this."
    elif any(
        term in message
        for term in ("missing item", "item missing", "missing from your delivery")
    ):
        body = "We’re sorry an item was missing from your delivery. Please share the name or a brief description of the missing item so we can verify the details and review the appropriate next step."
    elif any(
        term in message
        for term in ("delivery", "delivered", "shipment", "order status")
    ):
        body = "Please share your order ID so we can check the latest status and help you with the next steps."
    else:
        body = "Could you please share a little more detail so we can look into this and help you?"
    return format_customer_response(body, company_name=company_name, max_length=600)
