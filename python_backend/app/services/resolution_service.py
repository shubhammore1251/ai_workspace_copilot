from app.services.ticket_ingestion import customer_history


def build_resolution_context(ticket, history: dict, triage: dict) -> dict:
    """Build a reviewable, evidence-bounded handoff; does not send customer messages."""
    return {
        "ticket_id": str(ticket.id),
        "subject": ticket.subject,
        "customer_message": ticket.body,
        "customer_history": history,
        "triage": triage,
        "evidence": [],
        "draft_response": None,
        "recommended_action": triage.get("recommended_action", "draft_response"),
        "review_status": "pending_human_review",
        "safety_note": "No customer-facing message or external action is sent without human approval.",
    }
