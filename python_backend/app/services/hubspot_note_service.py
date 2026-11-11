"""Trusted HubSpot internal-note argument binding for ticket-scoped actions."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

def bind_hubspot_note_to_ticket(
    db: Session,
    *,
    user_id: uuid.UUID,
    ticket_conversation_id: uuid.UUID | None,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Bind a HubSpot note to the authenticated HubSpot ticket, never an LLM ID."""
    if ticket_conversation_id is None:
        raise ValueError("HubSpot notes can only be created from a ticket conversation.")

    from app.models.support_ticket import SupportTicket
    from app.models.ticket_intelligence import TicketConversation

    conversation = db.scalar(
        select(TicketConversation).where(
            TicketConversation.id == ticket_conversation_id,
            TicketConversation.user_id == user_id,
        )
    )
    if conversation is None:
        raise ValueError("The current ticket conversation is unavailable.")

    ticket = db.scalar(
        select(SupportTicket).where(
            SupportTicket.id == conversation.ticket_id,
            SupportTicket.user_id == user_id,
        )
    )
    if ticket is None or str(ticket.source or "").lower() != "hubspot":
        raise ValueError("HubSpot notes are only supported for HubSpot-origin tickets.")

    metadata = ticket.source_metadata or {}
    external_ticket_id = str(metadata.get("external_ticket_id") or "").strip()
    if not external_ticket_id:
        raise ValueError("This ticket does not have a stored HubSpot ticket ID.")

    note_body = arguments.get("hs_note_body")
    if not isinstance(note_body, str) or not note_body.strip():
        raise ValueError("The internal note body is required.")

    # The association is application-derived. Any association IDs supplied by
    # the model are discarded so a note cannot be attached to another CRM record.
    prepared = dict(arguments)
    prepared["hs_note_body"] = note_body.strip()[:65536]
    prepared["hs_timestamp"] = (
        str(prepared.get("hs_timestamp") or "").strip()
        or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    prepared["associations"] = [
        {
            "to": {"id": external_ticket_id},
            "types": [
                {
                    "associationCategory": "HUBSPOT_DEFINED",
                    "associationTypeId": 228,
                }
            ],
        }
    ]
    return prepared
