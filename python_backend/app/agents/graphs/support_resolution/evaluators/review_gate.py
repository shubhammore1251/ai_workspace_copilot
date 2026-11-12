from __future__ import annotations
from typing import Any
from app.agents.graphs.support_resolution.state import ResolutionState
from app.services.ticket_ingestion import is_general_policy_question

def _trace(node: str, status: str = "completed", **details: Any) -> dict[str, Any]:
    return {"node": node, "status": status, **details}

def apply_human_review_gate(state: ResolutionState) -> dict[str, Any]:
    ticket = state["ticket"]
    ticket_text = " ".join(
        str(ticket.get(field) or "") for field in ("subject", "body")
    ).lower()
    evidence = [
        {
            "source": e["source"],
            "file_id": e["file_id"],
            "conversation_id": e["conversation_id"],
            "location": e.get("location"),
            "citation": e.get("citation"),
            "content": e.get("content", "")[:2000],
            "score": e.get("score"),
        }
        for e in state.get("evidence", [])
    ]
    ticket = state["ticket"]
    triage = state.get("triage") or {}
    source = str(ticket.get("source", "")).lower()
    metadata = ticket.get("source_metadata") or {}
    confidence = triage.get("confidence")
    policy_question = is_general_policy_question(
        str(ticket.get("subject", "")), str(ticket.get("body", ""))
    )
    category = str(triage.get("category", ticket.get("category", ""))).lower()
    priority = str(triage.get("priority", ticket.get("priority", "normal"))).lower()
    informational = category in {
        "how_to",
        "general_inquiry",
        "general inquiry",
        "faq",
        "product_information",
        "product information",
    } or (category in {"billing", "order"} and policy_question)
    sensitive_terms = (
        "my refund",
        "refund status",
        "where is my refund",
        "my order",
        "my transaction",
        "i was charged",
        "i paid",
        "i cancelled",
        "money not received",
        "money deducted",
        "charged twice",
        "wrong charge",
        "dispute this",
        "not delivered",
        "missing order",
        "damaged item",
        "wrong item",
        "cancel my order",
        "fraud",
        "scam",
        "data breach",
        "account takeover",
        "legal action",
        "lawyer",
        "police",
        "chargeback",
        "compensation for my",
    )
    delivery_configured = (
        source == "email"
        and bool(ticket.get("customer_email"))
        and bool(metadata.get("thread_id"))
        and bool(metadata.get("connector_connection_id"))
    ) or (source in {"webhook", "api"} and bool(metadata.get("callback_url")))
    company_knowledge_evidence = any(
        any(
            marker in str(item.get("source", "")).lower()
            for marker in ("policy", "support", "faq", "help", "knowledge", "guide")
        )
        for item in evidence
    )
    missing_information = list(triage.get("missing_information") or [])
    if policy_question:
        missing_information = [
            item
            for item in missing_information
            if item not in {"invoice_or_transaction_reference"}
        ]
    auto_send_eligible = bool(
        source in {"email", "webhook", "api"}
        and delivery_configured
        and informational
        and (
            policy_question
            or category
            in {
                "how_to",
                "faq",
                "product_information",
                "product information",
                "general_inquiry",
                "general inquiry",
            }
        )
        and priority in {"low", "normal"}
        and isinstance(confidence, (int, float))
        and confidence >= 0.70
        and not missing_information
        and not state.get("duplicate_of")
        and bool(evidence)
        and company_knowledge_evidence
        and state.get("draft_status") == "generated"
        and not any(term in ticket_text for term in sensitive_terms)
    )
    requires_human_review = not auto_send_eligible
    resolution = {
        "ticket_id": str(ticket.get("id", "")),
        "draft_response": state.get("draft_response"),
        "draft_status": state.get("draft_status", "not_generated"),
        "recommended_action": state.get("recommended_action", "draft_response"),
        "action_reason": (
            "Low-risk, evidence-backed informational question; eligible for automatic reply through the original intake channel."
            if auto_send_eligible
            else state.get("action_reason", "")
        ),
        "evidence": evidence,
        "citations": [item["citation"] for item in evidence if item.get("citation")],
        "evidence_note": "Evidence is retrieved from active, completed documents owned by the current user."
        if evidence
        else "No relevant workspace evidence was retrieved; verify product-specific claims before sending.",
        "customer_history": state.get("customer_history") or {},
        "duplicate_of": state.get("duplicate_of"),
        "review_status": "pending_human_review"
        if requires_human_review
        else "automatic_send_pending",
        "requires_human_review": requires_human_review,
        "auto_send_eligible": auto_send_eligible,
        "external_action_executed": False,
        "safety_note": (
            "This evidence-backed reply passed the automatic-send gate and will be delivered through the original intake channel."
            if auto_send_eligible
            else "This draft has not been sent. Human approval is required before any customer-facing action."
        ),
        "tool_result": state.get("tool_result"),
        "error": state.get("draft_error"),
    }
    return {
        "resolution": resolution,
        "execution_trace": [
            _trace(
                "human_review_gate",
                review_required=requires_human_review,
                auto_send_eligible=auto_send_eligible,
                delivery_source=source,
                external_action_executed=False,
            )
        ],
    }
