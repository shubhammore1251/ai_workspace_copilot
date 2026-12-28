from __future__ import annotations

from typing import Any
from time import perf_counter

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.services.ticket_thread_service import conversation_text
from app.core.config import settings  # Backward-compatible test/config access.
from app.agents.triage.nodes import run_triage_node
from app.agents.graphs.support_resolution.state import ResolutionState
from app.agents.graphs.support_resolution.prompts.resolution import (
    DRAFT_SYSTEM_PROMPT,
    REFINEMENT_SYSTEM_PROMPT,
)
from app.agents.graphs.support_resolution.nodes.generate_response import (
    MAX_CUSTOMER_RESPONSE_CHARS,
)
from app.agents.graphs.support_resolution.nodes.understand_ticket import (
    run as understand_ticket_node,
)
from app.agents.graphs.support_resolution.nodes.retrieve_operational_data import (
    run_customer_context as retrieve_customer_context_node,
    run_read_only_lookups as retrieve_operational_data_node,
)
from app.agents.graphs.support_resolution.nodes.retrieve_knowledge import (
    run as retrieve_knowledge_node,
)
from app.agents.graphs.support_resolution.nodes.process_evidence import (
    run as process_evidence_node,
)
from app.agents.graphs.support_resolution.nodes.build_context import (
    run as build_context_node,
)
from app.agents.graphs.support_resolution.nodes.generate_response import (
    run as generate_response_node,
)
from app.agents.graphs.support_resolution.nodes.evaluate_response import (
    run as evaluate_response_node,
)


def _extract_ticket_identifiers(ticket: dict[str, Any]) -> dict[str, str]:
    from app.agents.graphs.support_resolution.services.context_builder import (
        _extract_ticket_identifiers as extract,
    )

    return extract(ticket)


def _enforce_customer_response_limit(
    value: str, limit: int = MAX_CUSTOMER_RESPONSE_CHARS
) -> str:
    from app.agents.graphs.support_resolution.nodes.generate_response import (
        _enforce_customer_response_limit as enforce,
    )

    return enforce(value, limit)


def _run_triage(state: ResolutionState) -> dict[str, Any]:
    """Delegate ticket classification to the dedicated Triage Agent node."""
    return run_triage_node(state)


def _load_customer_context(state: ResolutionState) -> dict[str, Any]:
    from app.agents.graphs.support_resolution.nodes.retrieve_operational_data import (
        load_customer_context,
    )

    return load_customer_context(state)


def _retrieve_knowledge(state: ResolutionState) -> dict[str, Any]:
    """Backward-compatible adapter to the dedicated support retrieval service."""
    from app.agents.graphs.support_resolution.services.retrieval_service import (
        retrieve_ticket_knowledge,
    )

    return retrieve_ticket_knowledge(state)


def _prepare_context(state: ResolutionState) -> dict[str, Any]:
    from app.agents.graphs.support_resolution.services.context_builder import (
        prepare_resolution_context,
    )

    return prepare_resolution_context(state)


def _build_support_tool_query(state: ResolutionState) -> str | None:
    from app.agents.graphs.support_resolution.nodes.retrieve_operational_data import (
        build_support_tool_query,
    )

    return build_support_tool_query(state)


def _run_tools_agent(state: ResolutionState) -> dict[str, Any]:
    from app.agents.graphs.support_resolution.nodes.retrieve_operational_data import (
        run_read_only_lookups,
    )

    return run_read_only_lookups(state)


def _draft_response(state: ResolutionState) -> dict[str, Any]:
    from app.agents.graphs.support_resolution.nodes.generate_response import (
        generate_customer_response,
    )

    return generate_customer_response(state)


def _human_review_gate(state: ResolutionState) -> dict[str, Any]:
    from app.agents.graphs.support_resolution.evaluators.review_gate import (
        apply_human_review_gate,
    )

    return apply_human_review_gate(state)


def _timed_node(node_name: str, node_fn):
    """Attach wall-clock duration to each trace event emitted by a graph node."""

    def invoke(state: ResolutionState) -> dict[str, Any]:
        started = perf_counter()
        result = node_fn(state)
        elapsed_ms = round((perf_counter() - started) * 1000, 3)
        events = result.get("execution_trace", [])
        if events:
            result = {
                **result,
                "execution_trace": [
                    {**event, "node_elapsed_ms": elapsed_ms}
                    if isinstance(event, dict)
                    else event
                    for event in events
                ],
            }
        return result

    invoke.__name__ = f"timed_{node_name}"
    return invoke


def build_support_resolution_graph():
    """Compose the modular, evidence-grounded ticket-resolution pipeline."""
    graph = StateGraph(ResolutionState)
    graph.add_node(
        "understand_ticket", _timed_node("understand_ticket", understand_ticket_node)
    )
    graph.add_node(
        "retrieve_operational_data",
        _timed_node("retrieve_operational_data", retrieve_customer_context_node),
    )
    graph.add_node(
        "retrieve_knowledge", _timed_node("retrieve_knowledge", retrieve_knowledge_node)
    )
    graph.add_node(
        "process_evidence", _timed_node("process_evidence", process_evidence_node)
    )
    graph.add_node("build_context", _timed_node("build_context", build_context_node))
    graph.add_node(
        "operational_lookups",
        _timed_node("operational_lookups", retrieve_operational_data_node),
    )
    graph.add_node(
        "generate_response", _timed_node("generate_response", generate_response_node)
    )
    graph.add_node(
        "evaluate_response", _timed_node("evaluate_response", evaluate_response_node)
    )

    graph.add_edge(START, "understand_ticket")
    graph.add_edge("understand_ticket", "retrieve_operational_data")
    graph.add_edge("retrieve_operational_data", "retrieve_knowledge")
    graph.add_edge("retrieve_knowledge", "process_evidence")
    graph.add_edge("process_evidence", "operational_lookups")
    graph.add_edge("operational_lookups", "build_context")
    graph.add_edge("build_context", "generate_response")
    graph.add_edge("generate_response", "evaluate_response")
    graph.add_edge("evaluate_response", END)
    return graph.compile()


support_resolution_graph = build_support_resolution_graph()


def run_support_resolution(
    *,
    ticket: Any,
    triage: dict[str, Any] | None = None,
    customer_history: dict[str, Any] | None = None,
    duplicate_of: Any = None,
    db: Session | None = None,
    user_id: Any = None,
    execution_id: Any = None,
    tool_query: str | None = None,
    conversation_id: Any = None,
    operator_query: str | None = None,
    draft_instructions: str | None = None,
) -> dict[str, Any]:
    """Run supervisor -> triage -> customer context -> knowledge -> tools (opt-in) -> resolution -> human review."""
    ticket_data = {
        "id": str(ticket.id),
        "subject": ticket.subject,
        "body": conversation_text(ticket),
        "customer_email": ticket.customer_email,
        "source": ticket.source,
        "priority": ticket.priority,
        "category": ticket.category,
        "source_metadata": dict(getattr(ticket, "source_metadata", None) or {}),
    }
    if db is None or user_id is None:
        # Unit callers can exercise deterministic routing/drafting without database access.
        result = support_resolution_graph.invoke(
            {
                "db": None,
                "user_id": user_id,
                "execution_id": execution_id,
                "conversation_id": conversation_id,
                "operator_query": operator_query,
                "ticket": ticket_data,
                "triage": triage or {},
                "customer_history": customer_history or {},
                "duplicate_of": str(duplicate_of) if duplicate_of else None,
                "tool_query": None,
                "draft_instructions": draft_instructions,
            }
        )
    else:
        result = support_resolution_graph.invoke(
            {
                "db": db,
                "user_id": user_id,
                "execution_id": execution_id,
                "conversation_id": conversation_id,
                "operator_query": operator_query,
                "ticket": ticket_data,
                "triage": triage or {},
                "customer_history": customer_history or {},
                "duplicate_of": str(duplicate_of) if duplicate_of else None,
                "tool_query": tool_query,
                "draft_instructions": draft_instructions,
            }
        )
    resolution = dict(result["resolution"])
    trace = result.get("execution_trace", [])
    resolution["execution_trace"] = trace
    from app.services.resolution_insights import build_resolution_insights

    resolution["resolution_insights"] = build_resolution_insights(
        ticket=ticket_data,
        triage=dict(result.get("triage") or triage or {}),
        resolution=resolution,
        execution_trace=trace,
        response_evaluation=result.get("response_evaluation"),
    )
    return resolution
