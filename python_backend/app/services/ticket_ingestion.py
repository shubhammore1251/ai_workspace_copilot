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
    "reporting": ("report", "export", "dashboard", "analytics", "csv download", "pdf export"),
    "shipping": ("shipping", "shipment", "delivery", "tracking number", "package"),
    "order": ("order", "purchase", "order number"),
    "billing": ("invoice", "billing", "charged", "payment", "refund", "subscription"),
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

    if category == "billing" and not any(
        term in text
        for term in ("invoice", "order", "transaction", "last four")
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
        "signals": [
            term for term in URGENT_TERMS if term in text
        ],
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


def customer_history(db: Session, user_id, email: str | None, exclude_ticket_id=None) -> dict:
    if not email:
        return {"available": False, "reason": "customer_email_not_provided"}
    statement = select(SupportTicket.status, SupportTicket.category).where(
        SupportTicket.user_id == user_id,
        SupportTicket.customer_email == email,
    )
    if exclude_ticket_id is not None:
        statement = statement.where(SupportTicket.id != exclude_ticket_id)
    rows = db.execute(
        statement.order_by(SupportTicket.created_at.desc()).limit(50)
    ).all()
    return {
        "available": True,
        "tickets_seen": len(rows),
        "open_tickets": sum(
            1
            for status, _ in rows
            if status in ("open", "triaged", "waiting_for_customer")
        ),
        "recent_categories": [category for _, category in rows[:5] if category],
        "use_policy": "Context for continuity only; never deprioritize a customer because they contacted support repeatedly.",
    }
