from __future__ import annotations

import json
import logging
import re
from typing import Any
from sqlalchemy import select
from app.models.workspace import Workspace
from app.services.ticket_ingestion import is_general_policy_question
from app.agents.graphs.support_resolution.state import ResolutionState

logger = logging.getLogger(__name__)

_IDENTIFIER_LABELS = {
    "order_id": "Order ID",
    "order_number": "Order number",
    "payment_id": "Payment ID",
    "transaction_id": "Transaction ID",
    "transaction_reference": "Transaction reference",
    "payment_reference": "Payment reference",
}


def _trace(node: str, status: str = "completed", **details: Any) -> dict[str, Any]:
    return {"node": node, "status": status, **details}


def _extract_ticket_identifiers(ticket: dict[str, Any]) -> dict[str, str]:
    """Expose only explicit order/payment identifiers; never infer or fabricate IDs."""
    found: dict[str, str] = {}
    metadata = ticket.get("source_metadata") or {}
    if isinstance(metadata, dict):
        for key, label in _IDENTIFIER_LABELS.items():
            value = metadata.get(key)
            if isinstance(value, (str, int)) and str(value).strip():
                found[label] = str(value).strip()[:100]

    message = f"{ticket.get('subject', '')}\n{ticket.get('body', '')}"
    patterns = (
        (
            "Order ID",
            r"\border\s*(?:id|number|no\.?)\s*[:#-]?\s*([A-Z0-9][A-Z0-9_-]{3,})",
        ),
        (
            "Payment ID",
            r"\bpayment\s*(?:id|reference)\s*[:#-]?\s*([A-Z0-9][A-Z0-9_-]{3,})",
        ),
        (
            "Transaction ID",
            r"\btransaction\s*(?:id|reference)\s*[:#-]?\s*([A-Z0-9][A-Z0-9_-]{3,})",
        ),
    )
    for label, pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match and label not in found:
            found[label] = match.group(1)[:100]
    return found


def prepare_resolution_context(state: ResolutionState) -> dict[str, Any]:
    ticket = state["ticket"]
    triage = state.get("triage") or {}
    priority = str(triage.get("priority", ticket.get("priority", "normal"))).lower()
    category = str(triage.get("category", ticket.get("category", "other"))).lower()
    signals = list(triage.get("signals") or [])
    history = state.get("customer_history") or {}
    company_name = "Support"
    db, user_id = state.get("db"), state.get("user_id")
    if db is not None and user_id is not None:
        try:
            workspace = db.scalar(
                select(Workspace)
                .where(Workspace.owner_user_id == user_id)
                .order_by(Workspace.created_at.asc())
                .limit(1)
            )
            if workspace is not None and str(workspace.name or "").strip():
                company_name = str(workspace.name).strip()
        except Exception:
            logger.warning(
                "Could not load workspace name for customer response signature",
                exc_info=True,
            )
    policy_question = is_general_policy_question(
        str(ticket.get("subject", "")), str(ticket.get("body", ""))
    )
    missing_information = list(triage.get("missing_information") or [])
    if policy_question:
        missing_information = [
            item
            for item in missing_information
            if item not in {"invoice_or_transaction_reference"}
        ]

    if priority == "urgent" or any(
        str(signal).lower()
        in {
            "data breach",
            "security incident",
            "account takeover",
            "production down",
            "service down",
            "outage",
        }
        for signal in signals
    ):
        action, reason = (
            "escalate",
            "Urgent or high-impact signals require human escalation.",
        )
    elif missing_information:
        action, reason = (
            "request_information",
            "Triage identified missing information needed to investigate.",
        )
    elif state.get("duplicate_of"):
        action, reason = (
            "review_possible_duplicate",
            "A possible duplicate ticket needs human review.",
        )
    else:
        action, reason = (
            "draft_response",
            "A response draft can be prepared for human review.",
        )

    context = {
        "company_name": company_name,
        "operator_request": str(state.get("operator_query") or "")[:2000],
        "recommended_action": action,
        "action_reason": reason,
        "ticket": {
            "id": str(ticket.get("id", "")),
            "subject": str(ticket.get("subject", ""))[:300],
            "body": str(ticket.get("body", ""))[:12000],
            "customer_email": ticket.get("customer_email"),
            "source": ticket.get("source", "portal"),
            "priority": priority,
            "category": category,
            "identifiers": _extract_ticket_identifiers(ticket),
        },
        "triage": {
            "routing_recommendation": triage.get("routing_recommendation", "support"),
            "missing_information": missing_information,
            "signals": signals,
            "confidence": triage.get("confidence"),
        },
        "customer_history": {
            "available": bool(history.get("available", False)),
            # Ticket volume is not claim history; omit it from customer-facing LLM context.
            "open_tickets": history.get("open_tickets", 0),
            "recent_categories": list(history.get("recent_categories") or [])[:5],
        },
        "duplicate_of": state.get("duplicate_of"),
        "knowledge_evidence": [
            {
                "source": e["source"],
                "citation": e["citation"],
                "content": e["content"][:3000],
            }
            for e in state.get("evidence", [])[:8]
        ],
    }
    return {
        "prepared_context": context,
        "recommended_action": action,
        "action_reason": reason,
        "execution_trace": [
            _trace("prepare_resolution_context", recommended_action=action)
        ],
    }


def estimate_tokens(text: str) -> int:
    """Conservative rough estimate; provider token counts remain authoritative."""
    return max(1, (len(text) + 3) // 4) if text else 0


def build_knowledge_context(
    evidence: list[dict[str, Any]], *, max_tokens: int = 3500
) -> tuple[str, dict[str, Any]]:
    """Build source-attributed evidence context under a conservative token budget."""
    budget_chars = max(0, max_tokens * 4)
    blocks: list[str] = []
    used_chars = 0
    included = 0
    truncated = False
    for item in evidence:
        block = (
            f"{item.get('citation', '[Document]')}\n{item.get('content', '')}".strip()
        )
        separator = "\n\n" if blocks else ""
        remaining = budget_chars - used_chars - len(separator)
        if remaining <= 0:
            truncated = True
            break
        if len(block) > remaining:
            if remaining < 120:
                truncated = True
                break
            block = block[:remaining]
            truncated = True
        blocks.append(block)
        used_chars += len(separator) + len(block)
        included += 1
        if truncated:
            break
    context = "\n\n".join(blocks)
    return context, {
        "context_characters": len(context),
        "estimated_tokens": estimate_tokens(context),
        "token_budget": max_tokens,
        "evidence_available": len(evidence),
        "evidence_included": included,
        "truncated": truncated,
    }


def _bound_operational_value(value: Any, *, depth: int = 0) -> Any:
    """Keep verified tool output structured while bounding untrusted provider payloads."""
    if depth >= 4:
        return str(value)[:300]
    if isinstance(value, dict):
        return {
            str(key)[:80]: _bound_operational_value(item, depth=depth + 1)
            for key, item in list(value.items())[:30]
        }
    if isinstance(value, list):
        return [_bound_operational_value(item, depth=depth + 1) for item in value[:8]]
    if isinstance(value, str):
        return value[:1200]
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return str(value)[:300]


def _bound_operational_payload(value: Any) -> Any:
    bounded = _bound_operational_value(value)
    serialized = json.dumps(bounded, ensure_ascii=False, default=str)
    if len(serialized) <= 5000:
        return bounded
    if isinstance(bounded, dict):
        data_preview = json.dumps(
            bounded.get("data", {}), ensure_ascii=False, default=str
        )[:3500]
        return {
            "status": str(bounded.get("status") or "unknown")[:50],
            "summary": str(bounded.get("summary") or "")[:1000],
            "error": str(bounded.get("error") or "")[:300],
            "data_preview": data_preview,
            "truncated": True,
        }
    return {"result_preview": serialized[:4500], "truncated": True}


def build_generation_context(
    base: dict[str, Any], *, max_tokens: int = 5000
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Bound the complete serialized generation context, preserving ticket fields."""
    context = dict(base)
    ticket = dict(context.get("ticket") or {})
    if "body" in ticket:
        ticket["body"] = str(ticket.get("body") or "")[:6000]
    if "subject" in ticket:
        ticket["subject"] = str(ticket.get("subject") or "")[:300]
    context["ticket"] = ticket
    original_evidence = list(context.get("knowledge_evidence") or [])
    context["knowledge_evidence"] = []
    if context.get("operational_lookup") is not None:
        context["operational_lookup"] = _bound_operational_payload(
            context["operational_lookup"]
        )
    budget_chars = max(0, max_tokens * 4)
    base_chars = len(json.dumps(context, ensure_ascii=False, default=str))
    remaining = max(0, budget_chars - base_chars - 2)
    bounded: list[dict[str, Any]] = []
    for item in original_evidence:
        candidate = {
            "source": str(item.get("source") or "Workspace document")[:300],
            "citation": str(item.get("citation") or "[Workspace document]")[:500],
            "content": str(item.get("content") or "")[:2500],
        }
        overhead = len(
            json.dumps({**candidate, "content": ""}, ensure_ascii=False, default=str)
        )
        content_budget = remaining - overhead
        if content_budget <= 0:
            break
        if len(candidate["content"]) > content_budget:
            candidate["content"] = candidate["content"][:content_budget]
        bounded.append(candidate)
        remaining -= len(json.dumps(candidate, ensure_ascii=False, default=str))
        if remaining <= 0:
            break
    context["knowledge_evidence"] = bounded
    serialized = json.dumps(context, ensure_ascii=False, default=str)
    return context, {
        "generation_context_characters": len(serialized),
        "estimated_tokens": estimate_tokens(serialized),
        "token_budget": max_tokens,
        "evidence_items_included": len(bounded),
        "evidence_items_available": len(original_evidence),
        "operational_lookup_included": context.get("operational_lookup") is not None,
        "truncated": len(bounded) < len(original_evidence)
        or any(
            str(bounded[index].get("content", ""))
            != str(original_evidence[index].get("content", ""))[:2500]
            for index in range(min(len(bounded), len(original_evidence)))
        ),
    }
