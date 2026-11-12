from __future__ import annotations
import logging
import uuid
from typing import Any
from app.agents.graphs.support_resolution.state import ResolutionState
from app.agents.graphs.support_resolution.services.context_builder import _extract_ticket_identifiers
from app.services.ticket_ingestion import customer_history, detect_duplicate

logger = logging.getLogger(__name__)

def _trace(node: str, status: str = "completed", **details: Any) -> dict[str, Any]:
    return {"node": node, "status": status, **details}

def load_customer_context(state: ResolutionState) -> dict[str, Any]:
    db, user_id, ticket = state.get("db"), state.get("user_id"), state["ticket"]
    email = ticket.get("customer_email")
    if db is None or user_id is None:
        history = state.get("customer_history") or {
            "available": False,
            "reason": "database_context_unavailable",
        }
        duplicate_id = state.get("duplicate_of")
    else:
        history = customer_history(
            db,
            user_id,
            email,
            exclude_ticket_id=uuid.UUID(str(ticket["id"]))
            if ticket.get("id")
            else None,
        )
        duplicate = detect_duplicate(
            db,
            user_id,
            email,
            str(ticket.get("subject", "")),
            str(ticket.get("body", "")),
            exclude_ticket_id=(
                uuid.UUID(str(ticket["id"])) if ticket.get("id") else None
            ),
        )
        current_id = str(ticket.get("id", ""))
        duplicate_id = (
            str(duplicate.id)
            if duplicate is not None and str(duplicate.id) != current_id
            else state.get("duplicate_of")
        )
    return {
        "customer_history": history,
        "duplicate_of": duplicate_id,
        "execution_trace": [
            _trace(
                "customer_history",
                available=history.get("available", False),
                duplicate_detected=bool(duplicate_id),
            )
        ],
    }

def build_support_tool_query(state: ResolutionState) -> str | None:
    """Build a bounded, read-only lookup from identifiers explicitly supplied by the customer."""
    ticket = state.get("ticket") or {}
    subject = str(ticket.get("subject") or "")
    body = str(ticket.get("body") or "")
    text = f"{subject}\n{body}".lower()

    investigation_terms = (
        "payment", "paid", "charged", "deducted", "transaction", "refund",
        "order", "not confirmed", "not created", "missing order",
    )
    if not any(term in text for term in investigation_terms):
        return None

    identifiers = _extract_ticket_identifiers(ticket)
    if not identifiers:
        return None

    customer_email = str(ticket.get("customer_email") or "").strip()
    identifier_text = ", ".join(f"{label}: {value}" for label, value in identifiers.items())
    return (
        "Perform a READ-ONLY investigation using only the currently connected integrations. "
        "Find payment/transaction and associated order records matching these exact customer-provided "
        f"identifiers: {identifier_text}. Customer email: {customer_email or 'not supplied'}. "
        f"Ticket subject: {subject[:300]}. Customer report: {body[:3000]}. "
        "Do not create, update, cancel, refund, send, or otherwise modify anything. "
        "Return the exact tool/provider used, matching record identifiers, current status fields, "
        "amount/currency where returned, timestamps, and any ambiguity. If no connected read tool "
        "can verify the record, explicitly say that status is unverified. Do not infer success or "
        "failure from the customer's statement alone."
    )[:8000]

def run_read_only_lookups(state: ResolutionState) -> dict[str, Any]:
    """Run read-only lookup for ticket-supplied transaction/order identifiers."""
    tool_query = str(state.get("tool_query") or "").strip()
    query_source = "operator"
    if not tool_query:
        tool_query = build_support_tool_query(state) or ""
        query_source = "ticket_identifiers"
    if not tool_query:
        return {
            "tool_result": None,
            "execution_trace": [
                _trace("tools_agent", status="skipped", reason="no_explicit_tool_query")
            ],
        }
    if state.get("db") is None or state.get("user_id") is None:
        return {
            "tool_result": None,
            "execution_trace": [
                _trace("tools_agent", status="skipped", reason="connected_account_context_unavailable")
            ],
        }
    try:
        from app.agents.tools_agent.agent import run_tools_actions_agent

        result = run_tools_actions_agent(state["db"], state["user_id"], tool_query)
        return {
            "tool_result": result,
            "execution_trace": [
                _trace(
                    "tools_agent",
                    status=result.get("status", "unknown"),
                    query_source=query_source,
                    result_count=len((result.get("data") or {}).get("tool_results", [])),
                    error=result.get("error"),
                )
            ],
        }
    except Exception as exc:
        logger.exception("Support workflow tools agent failed")
        result = {
            "status": "failed",
            "summary": "The requested read-only tool operation could not be completed.",
            "error": type(exc).__name__,
            "data": {},
        }
        return {
            "tool_result": result,
            "execution_trace": [
                _trace("tools_agent", status="failed", error=type(exc).__name__)
            ],
        }


# Explicit graph-node adapter name.
run_customer_context = load_customer_context
