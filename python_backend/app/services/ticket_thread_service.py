"""Keep an email conversation on one ticket.

Messages after the first one live in ``ticket.source_metadata["messages"]``.
"""

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SupportTicket

_QUOTE_START = re.compile(
    r"^(?:>|On .{5,200}wrote:\s*$|On .{5,100}$\n.{0,100}wrote:\s*$|-{2,}\s*Original Message)",
    re.MULTILINE,
)
# A closing "thanks" does not need to reopen the ticket.
_CLOSING = re.compile(
    r"^(?:ok(?:ay)?|thanks?|thank you|got it|great|perfect)"
    r"(?:[\s,]+(?:so much|a lot|thanks?|thank you))?[\s.!]*$",
    re.IGNORECASE,
)


def new_text(body: str) -> str:
    """Drop the quoted history that mail clients append to a reply."""
    match = _QUOTE_START.search(body)
    return (body[: match.start()] if match else body).strip() or body.strip()


def add_message(ticket: SupportTicket, sender: str, text: str, message_id: str = ""):
    metadata = dict(ticket.source_metadata or {})
    metadata["messages"] = [
        *(metadata.get("messages") or []),
        {
            "from": sender,
            "text": text[:5000],
            "at": datetime.now(timezone.utc).isoformat(),
            "id": message_id,
        },
    ]
    ticket.source_metadata = metadata


def conversation_text(ticket: SupportTicket) -> str:
    """What the drafting graph reads: the latest reply first, then history."""
    messages = (getattr(ticket, "source_metadata", None) or {}).get("messages") or []
    if not any(item["from"] == "customer" for item in messages):
        return ticket.body
    latest = next(m for m in reversed(messages) if m["from"] == "customer")
    history = [f"Customer: {ticket.body[:1500]}"] + [
        f"{'Support' if m['from'] == 'agent' else 'Customer'}: {m['text'][:600]}"
        for m in messages
        if m is not latest
    ]
    return (
        f"Latest customer reply:\n{latest['text'][:2000]}\n\n"
        "Earlier conversation, oldest first:\n" + "\n".join(history[-6:])
    )


def append_customer_reply(
    db: Session,
    user_id: uuid.UUID,
    *,
    thread_id: str,
    message_id: str,
    sender: str,
    body: str,
) -> SupportTicket | None:
    """Attach a reply to its ticket. Returns None when it is not a known reply."""
    if not thread_id:
        return None
    ticket = db.scalar(
        select(SupportTicket)
        .where(
            SupportTicket.user_id == user_id,
            SupportTicket.source_metadata["thread_id"].as_string() == thread_id,
        )
        .order_by(SupportTicket.created_at)
        .limit(1)
        .with_for_update()
    )
    # Only the original customer may add to the ticket.
    if (
        ticket is None
        or (ticket.customer_email or "").casefold() != sender.casefold()
    ):
        return None
    metadata = ticket.source_metadata or {}
    if message_id == metadata.get("original_message_id"):
        return None
    if any(m.get("id") == message_id for m in metadata.get("messages") or []):
        return ticket

    text = new_text(body)
    add_message(ticket, "customer", text, message_id)
    if ticket.status == "spam" or _CLOSING.match(text):
        db.commit()
        return ticket

    # Reopen without calling AI: the operator writes a reply or asks for a draft.
    resolution = dict(ticket.resolution or {})
    if resolution.get("draft_response"):
        resolution["draft_history"] = [
            *(resolution.get("draft_history") or []),
            {"draft_response": resolution["draft_response"]},
        ][-10:]
    resolution.update(
        draft_response=None,
        draft_status="not_started",
        execution_status="not_started",
        review_status="pending_human_review",
        review_decision=None,
        email_send_status="not_sent",
        email_send_retryable=False,
        email_send_error=None,
        email_sent_at=None,
        active_workflow_run_id=None,
    )
    ticket.resolution = resolution
    ticket.status = "open"
    ticket.resolved_at = None
    db.commit()
    return ticket
