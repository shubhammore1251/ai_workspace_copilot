from __future__ import annotations

import re
import uuid
from email.utils import parseaddr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.llm import UsageContext
from app.models.integration_credential import IntegrationEvent
from app.models.support_ticket import SupportTicket
from app.services.ticket_ingestion import (
    classify_ticket,
    customer_history,
    detect_duplicate,
)
from app.services.resolution_service import build_resolution_context
from app.services.email_classification_service import classify_support_email
from app.services.ticket_contract import normalize_ticket_fields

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
    subject: str,
    body: str,
    sender: str | None = None,
    subject_keywords: list[str] | None = None,
) -> tuple[bool, str]:
    subject_clean = re.sub(r"\s+", " ", subject or "").strip().lower()
    body_clean = re.sub(r"\s+", " ", body or "").strip().lower()

    if not subject_clean or subject_clean in JUNK_SUBJECTS:
        return False, "empty_or_low_quality_subject"

    if len(body_clean) < 20:
        return False, "body_too_short"

    # Configured subject keywords are intentionally not used as a gate.
    # A customer can describe a real problem without using predefined terms.

    # Reject promotional and automated emails.
    if any(
        term in subject_clean or term in body_clean[:1200]
        for term in NON_SUPPORT_SIGNALS
    ):
        return False, "automated_or_promotional_email"

    _, parsed_sender = parseaddr(sender or "")

    if parsed_sender and parsed_sender.lower().startswith(("no-reply@", "noreply@")):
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
    subject_keywords: list[str] | None = None,
    email_labels: list[str] | None = None,
    email_delivery_metadata: dict | None = None,
    category: str | None = None,
    priority: str | None = None,
    callback_url: str | None = None,
    hold_reason: str | None = None,
) -> tuple[str, SupportTicket | None, str | None]:
    """Idempotently persist an external event and its ticket in one DB transaction."""
    existing_event = db.scalar(
        select(IntegrationEvent).where(
            IntegrationEvent.user_id == user_id,
            IntegrationEvent.source == source,
            IntegrationEvent.external_id == external_id,
        )
    )

    if existing_event and existing_event.outcome == "created":
        ticket = (
            db.get(SupportTicket, existing_event.ticket_id)
            if existing_event.ticket_id
            else None
        )
        return "duplicate", ticket, "event_already_processed"

    if existing_event and existing_event.outcome == "skipped":
        # Preserve the persisted skip decision to avoid repeated LLM calls
        # for the same unread non-support email on every polling interval.
        return "skipped", None, "previously_classified_non_support"

    # Stop expensive classification once the user's daily ticket quota is exhausted.
    # The actual usage event is recorded only if a new ticket is persisted below.
    from app.services.usage_limits import enforce_limit

    enforce_limit(db, user_id, "tickets_per_day", consume=False)

    # New/unprocessed emails are classified using their subject and body.
    # unread in Gmail, so a later classifier/prompt improvement can recover a
    # legitimate support request without deleting its audit event.
    email_classification_data = None
    if source == "email":
        classification = classify_support_email(
            subject=subject,
            body=body,
            sender=customer_email,
            subject_keywords=subject_keywords,
            gmail_labels=email_labels,
            usage_context=UsageContext(
                workflow="external_ticket_ingestion",
                agent_name="email_classification",
                operation="email_classification",
                user_id=user_id,
            ),
        )
        email_classification_data = classification.model_dump()
        if not classification.is_support_request:
            if existing_event:
                existing_event.outcome = "skipped"
                existing_event.ticket_id = None
            else:
                db.add(
                    IntegrationEvent(
                        user_id=user_id,
                        source=source,
                        external_id=external_id,
                        outcome="skipped",
                    )
                )
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
            return (
                "skipped",
                None,
                f"{classification.classification}: {classification.reason}",
            )
    normalized = normalize_ticket_fields(
        subject=subject, body=body, category=category, priority=priority
    )
    subject = normalized["subject"]
    body = normalized["body"]
    triage = normalized["triage"]
    duplicate = detect_duplicate(db, user_id, customer_email, subject, body)
    # Held spam must not use up the quota meant for real customers.
    if duplicate is None and not hold_reason:
        from app.services.usage_limits import enforce_limit

        enforce_limit(db, user_id, "tickets_per_day")
    history = customer_history(db, user_id, customer_email)
    ticket = SupportTicket(
        user_id=user_id,
        customer_email=customer_email,
        subject=subject,
        body=body,
        source=source,
        source_metadata=(
            dict(email_delivery_metadata)
            if source == "email" and email_delivery_metadata
            else (
                {
                    "provider": "hubspot",
                    "external_ticket_id": external_ticket_id or external_id,
                    "sync_status": "imported",
                }
                if source == "hubspot"
                else (
                    {
                        "provider": source,
                        "external_ticket_id": external_ticket_id or external_id,
                        "callback_url": callback_url,
                    }
                    if source in {"webhook", "api", "dataset"}
                    else None
                )
            )
        ),
        status="possible_duplicate" if duplicate else "triaged",
        category=normalized["category"],
        priority=normalized["priority"],
        triage={
            **triage,
            "customer_history": history,
            "duplicate_confidence": "high" if duplicate else None,
            "ingestion_source": event_source or source,
            "external_ticket_id": external_ticket_id,
            **(
                {"email_classification": email_classification_data}
                if email_classification_data is not None
                else {}
            ),
            # Retained for backward compatibility with existing consumers.
            **(
                {"email_delivery": email_delivery_metadata}
                if source == "email" and email_delivery_metadata
                else {}
            ),
        },
    )
    if duplicate:
        ticket.duplicate_of = duplicate.id
    if hold_reason:
        ticket.status = "spam"
        ticket.triage = {**ticket.triage, "spam_reason": hold_reason}
    db.add(ticket)
    db.flush()
    ticket.resolution = build_resolution_context(ticket, history, triage)
    if existing_event:
        existing_event.outcome = "created"
        existing_event.ticket_id = ticket.id
    else:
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
    # Dispatch resolution only after the ticket and its integration event commit.
    # The workflow service is idempotent and records enqueue failures for visibility.
    # A held ticket runs no AI until an operator clicks "Generate response".
    if not hold_reason:
        from app.services.ticket_workflow_service import start_ticket_workflow

        start_ticket_workflow(db, ticket)
    return "created", ticket, None
