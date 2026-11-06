import re
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models.support_ticket import SupportTicket

URGENT_TERMS = (
    "data breach",
    "security incident",
    "account takeover",
    "production down",
    "service down",
    "cannot log in",
    "payment failed",
    "charged twice",
    "outage",
    "urgent",
)
CATEGORY_TERMS = {
    "reporting": (
        "report",
        "export",
        "dashboard",
        "analytics",
        "csv download",
        "pdf export",
    ),
    "shipping": (
        "shipping",
        "shipment",
        "delivery",
        "delivered",
        "tracking number",
        "package",
    ),
    # Billing precedes generic order terms so payment/refund tickets are not
    # misrouted merely because the customer mentions an order.
    "billing": (
        "invoice",
        "billing",
        "charged",
        "payment",
        "refund",
        "subscription",
        "transaction",
        "debited",
        "deducted",
    ),
    "order": ("order", "purchase", "order number"),
    "account_access": (
        "login",
        "log in",
        "password",
        "locked out",
        "authentication",
        "mfa",
    ),
    "bug": ("error", "bug", "crash", "broken", "exception", "not working"),
    "integration": ("api", "webhook", "integration", "sync", "connector"),
    "how_to": ("how do i", "how to", "where can i", "documentation", "configure"),
}


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def is_general_policy_question(subject: str, body: str) -> bool:
    """Return True when the customer asks about a general policy, not a personal case status."""
    text = _norm(f"{subject} {body}")
    if any(
        phrase in text
        for phrase in (
            "my refund status",
            "where is my refund",
            "has my refund",
            "my order status",
            "track my order",
            "payment status",
            "was my payment",
            "has my payment",
        )
    ):
        return False
    has_policy_topic = any(
        term in text
        for term in (
            "refund",
            "return",
            "cancellation",
            "cancel",
            "exchange",
            "warranty",
            "subscription",
            "billing",
            "payment",
        )
    )
    asks_general_rule = any(
        phrase in text
        for phrase in (
            "policy",
            "policies",
            "timeline",
            "timeframe",
            "time frame",
            "how long",
            "how many days",
            "what are your",
            "what is your",
            "could you explain",
            "can you explain",
            "please explain",
            "explain your",
            "what happens if",
            "when can i",
        )
    )
    return has_policy_topic and asks_general_rule


def has_payment_or_transaction_reference(subject: str, body: str) -> bool:
    """Recognize customer-provided payment/transaction references for safe lookup."""
    text = f"{subject}\n{body}"
    return bool(
        re.search(
            r"\b(?:payment|transaction|txn)\s*(?:reference|ref|id|number|no\.?)\s*(?:is\s+|[:#-]\s*)?([A-Z0-9][A-Z0-9_-]*\d[A-Z0-9_-]*)\b",
            text,
            flags=re.IGNORECASE,
        )
    )


def has_order_or_invoice_reference(subject: str, body: str) -> bool:
    """Recognize actual order/invoice identifiers, not generic mentions of them."""
    text = f"{subject}\n{body}"
    return bool(
        re.search(
            r"\b(?:order|invoice)\s+(?:(?:reference|ref|id|number|no\.?)\s*(?:is\s+|[:#-]\s*)?)?([A-Z0-9][A-Z0-9_-]*\d[A-Z0-9_-]*)\b",
            text,
            flags=re.IGNORECASE,
        )
    )


def classify_ticket(subject: str, body: str) -> dict:
    text = _norm(subject + " " + body)

    category = next(
        (
            name
            for name, terms in CATEGORY_TERMS.items()
            if any(term in text for term in terms)
        ),
        "other",
    )

    security_incident = any(
        term in text
        for term in (
            "data breach",
            "account takeover",
            "security incident",
        )
    )

    urgent = any(term in text for term in URGENT_TERMS)

    priority = (
        "urgent"
        if urgent
        else (
            "high"
            if any(
                term in text
                for term in (
                    "blocked",
                    "deadline",
                    "multiple users",
                    "business stopped",
                    "end of the day",
                    "by today",
                    "due today",
                )
            )
            else "normal"
        )
    )

    missing = []

    if not subject.strip():
        missing.append("subject")

    if len(body.strip()) < 20:
        missing.append("steps_to_reproduce_or_more_detail")

    if (
        category == "billing"
        and not is_general_policy_question(subject, body)
        and not has_order_or_invoice_reference(subject, body)
        and not has_payment_or_transaction_reference(subject, body)
        and "last four" not in text
    ):
        missing.append("invoice_or_transaction_reference")

    if security_incident or urgent:
        action = "escalate"
    elif missing:
        action = "request_information"
    else:
        action = "draft_response"

    routing_recommendation = (
        "security"
        if security_incident
        else (
            "engineering"
            if category == "bug"
            else ("billing" if category == "billing" else "support")
        )
    )

    return {
        "category": category,
        "priority": priority,
        "routing_recommendation": routing_recommendation,
        "missing_information": missing,
        "recommended_action": action,
        "confidence": 0.72 if category != "other" else 0.4,
        "signals": [term for term in URGENT_TERMS if term in text],
        "requires_human_review": True,
    }


def detect_duplicate(
    db: Session,
    user_id,
    email: str | None,
    subject: str,
    body: str,
    exclude_ticket_id=None,
):
    if not email:
        return None
    filters = [
        SupportTicket.user_id == user_id,
        SupportTicket.customer_email == email,
        SupportTicket.status.in_(["open", "triaged", "waiting_for_customer"]),
    ]
    if exclude_ticket_id is not None:
        filters.append(SupportTicket.id != exclude_ticket_id)
    candidates = db.scalars(
        select(SupportTicket)
        .where(*filters)
        .order_by(SupportTicket.created_at.desc())
        .limit(10)
    ).all()
    new = set(_norm(subject + " " + body).split())
    for item in candidates:
        old = set(_norm(item.subject + " " + item.body).split())
        if len(new | old) and len(new & old) / len(new | old) >= 0.82:
            return item
    return None


def customer_history(
    db: Session, user_id, email: str | None, exclude_ticket_id=None
) -> dict:
    """Return actual same-customer tickets, scoped to the authenticated owner.

    `tickets_seen` is retained for backwards compatibility, but callers should use
    `tickets` for history and must never interpret ticket count as claim count.
    """
    if not email:
        return {
            "available": False,
            "reason": "customer_email_not_provided",
            "tickets": [],
        }

    statement = select(SupportTicket).where(
        SupportTicket.user_id == user_id,
        SupportTicket.customer_email == email,
    )
    if exclude_ticket_id is not None:
        statement = statement.where(SupportTicket.id != exclude_ticket_id)
    rows = db.scalars(
        statement.order_by(SupportTicket.created_at.desc()).limit(100)
    ).all()
    open_statuses = {
        "open",
        "new",
        "triaged",
        "drafted",
        "awaiting_review",
        "approved_for_manual_send",
        "waiting_for_customer",
        "in_progress",
    }
    tickets = [
        {
            "ticket_id": str(row.id),
            "subject": str(row.subject or "")[:300],
            "status": str(row.status or "unknown"),
            "category": str(row.category or "unknown"),
            "priority": str(row.priority or "normal"),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]
    return {
        "available": True,
        "tickets_seen": len(tickets),
        "open_tickets": sum(1 for item in tickets if item["status"] in open_statuses),
        "recent_categories": [
            item["category"] for item in tickets[:5] if item["category"] != "unknown"
        ],
        "tickets": tickets,
        "truncated": len(tickets) == 100,
        "use_policy": "Ticket history is not refund-claim history. Never infer prior claims from ticket counts.",
    }
