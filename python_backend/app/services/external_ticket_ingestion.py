from __future__ import annotations
import re
import uuid
from email.utils import parseaddr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models.integration_credential import IntegrationEvent
from app.models.support_ticket import SupportTicket
from app.services.ticket_ingestion import (
    classify_ticket,
    customer_history,
    detect_duplicate,
)
from app.services.resolution_service import build_resolution_context

JUNK_SUBJECTS = {
    "test",
    "hello",
    "hi",
    "asdf",
    "testing",
    "sample",
    "spam",
    "no subject",
}

SUPPORT_SIGNALS = (
    "help",
    "support",
    "issue",
    "problem",
    "error",
    "bug",
    "broken",
    "failed",
    "failure",
    "not working",
    "cannot",
    "can't",
    "unable",
    "refund",
    "payment",
    "invoice",
    "billing",
    "login",
    "log in",
    "password",
    "account",
    "request",
    "question",
    "please assist",
    "urgent",
    "outage",
    "crash",
    "incorrect",
    "missing",
    "complaint",
    "delivery",
    "order",
    "subscription",
)

NON_SUPPORT_SIGNALS = (
    "unsubscribe",
    "newsletter",
    "promotional offer",
    "limited time offer",
    "marketing campaign",
    "your daily digest",
    "out of office",
    "automatic reply",
    "delivery status notification",
)


def email_qualifies_for_support(
    subject: str, body: str, sender: str | None = None
) -> tuple[bool, str]:
    subject_clean = re.sub(r"\s+", " ", subject or "").strip().lower()
    body_clean = re.sub(r"\s+", " ", body or "").strip().lower()
    if not subject_clean or subject_clean in JUNK_SUBJECTS:
        return False, "empty_or_low_quality_subject"
    if len(body_clean) < 20:
        return False, "body_too_short"
    if any(
        term in subject_clean or term in body_clean[:1200]
        for term in NON_SUPPORT_SIGNALS
    ):
        return False, "automated_or_promotional_email"
    _, parsed_sender = parseaddr(sender or "")
    if parsed_sender and (
        parsed_sender.startswith("no-reply@") or parsed_sender.startswith("noreply@")
    ):
        if any(
            term in subject_clean
            for term in (
                "newsletter",
                "digest",
                "promotion",
                "receipt",
                "delivery status",
            )
        ):
            return False, "automated_non_support_sender"
    text = f"{subject_clean} {body_clean[:5000]}"
    has_signal = any(signal in text for signal in SUPPORT_SIGNALS)
    has_request_shape = "?" in text or any(
        phrase in text
        for phrase in (
            "i need",
            "i am unable",
            "i'm unable",
            "could you",
            "can you",
            "please help",
            "please fix",
        )
    )
    if not has_signal and not has_request_shape:
        return False, "no_support_intent_detected"
    return True, "support_intent_detected"


def persist_external_ticket(
    db: Session,
    *,
    user_id: uuid.UUID,
    source: str,
    external_id: str,
    customer_email: str | None,
    subject: str,
    body: str,
    event_source: str | None = None,
    external_ticket_id: str | None = None,
) -> tuple[str, SupportTicket | None, str | None]:
    """Idempotently persist an external event and its ticket in one DB transaction."""
    existing_event = db.scalar(
        select(IntegrationEvent).where(
            IntegrationEvent.user_id == user_id,
            IntegrationEvent.source == source,
            IntegrationEvent.external_id == external_id,
        )
    )
    if existing_event:
        ticket = (
            db.get(SupportTicket, existing_event.ticket_id)
            if existing_event.ticket_id
            else None
        )
        return "duplicate", ticket, "event_already_processed"
    if source == "email":
        qualifies, reason = email_qualifies_for_support(subject, body, customer_email)
        if not qualifies:
            event = IntegrationEvent(
                user_id=user_id,
                source=source,
                external_id=external_id,
                outcome="skipped",
            )
            db.add(event)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
            return "skipped", None, reason
    duplicate = detect_duplicate(db, user_id, customer_email, subject, body)
    triage = classify_ticket(subject, body)
    history = customer_history(db, user_id, customer_email)
    ticket = SupportTicket(
        user_id=user_id,
        customer_email=customer_email,
        subject=subject.strip(),
        body=body.strip(),
        source=source,
        status="possible_duplicate" if duplicate else "triaged",
        category=triage["category"],
        priority=triage["priority"],
        triage={
            **triage,
            "customer_history": history,
            "duplicate_confidence": "high" if duplicate else None,
            "ingestion_source": event_source or source,
            "external_ticket_id": external_ticket_id,
        },
    )
    if duplicate:
        ticket.duplicate_of = duplicate.id
    db.add(ticket)
    db.flush()
    ticket.resolution = build_resolution_context(ticket, history, triage)
    db.add(
        IntegrationEvent(
            user_id=user_id,
            source=source,
            external_id=external_id,
            outcome="created",
            ticket_id=ticket.id,
        )
    )
    try:
        db.commit()
        db.refresh(ticket)
    except IntegrityError:
        db.rollback()
        event = db.scalar(
            select(IntegrationEvent).where(
                IntegrationEvent.user_id == user_id,
                IntegrationEvent.source == source,
                IntegrationEvent.external_id == external_id,
            )
        )
        ticket = (
            db.get(SupportTicket, event.ticket_id)
            if event and event.ticket_id
            else None
        )
        return "duplicate", ticket, "event_already_processed"
    return "created", ticket, None
