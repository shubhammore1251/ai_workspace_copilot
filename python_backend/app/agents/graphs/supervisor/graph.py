"""Ticket-ingestion supervisor graph.

The supervisor coordinates the ticket-ingestion workflow and delegates ticket
resolution to the Support Resolution graph. Global Chat orchestration has been
removed; Ticket Intelligence chat is handled by its dedicated worker.
"""

from __future__ import annotations

import uuid
from time import perf_counter
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.core.execution_logging import execution_log_context, log_execution_event
from app.agents.graphs.support_resolution.graph import run_support_resolution


class SupervisorState(TypedDict, total=False):
    db: Session
    user_id: uuid.UUID
    execution_id: uuid.UUID
    ticket: Any
    tool_query: str | None
    draft_instructions: str | None
    resolution: dict[str, Any]
    execution_trace: list[dict[str, Any]]


def _run_support_resolution(state: SupervisorState) -> dict[str, Any]:
    ticket = state["ticket"]
    resolution = run_support_resolution(
        ticket=ticket,
        triage=getattr(ticket, "triage", None) or {},
        customer_history=(getattr(ticket, "triage", None) or {}).get(
            "customer_history", {}
        ),
        duplicate_of=getattr(ticket, "duplicate_of", None),
        db=state["db"],
        user_id=state["user_id"],
        execution_id=state.get("execution_id"),
        tool_query=state.get("tool_query"),
        conversation_id=None,
        operator_query=None,
        draft_instructions=state.get("draft_instructions"),
    )
    trace = list(resolution.pop("execution_trace", []) or [])
    return {"resolution": resolution, "execution_trace": trace}


def build_supervisor_graph():
    """Build the ticket-only supervisor graph."""
    graph = StateGraph(SupervisorState)
    graph.add_node("support_resolution", _run_support_resolution)
    graph.add_edge(START, "support_resolution")
    graph.add_edge("support_resolution", END)
    return graph.compile()


supervisor_graph = build_supervisor_graph()


def run_support_ticket_workflow(
    db: Session,
    user_id: uuid.UUID,
    ticket: Any,
    tool_query: str | None = None,
    draft_instructions: str | None = None,
) -> dict[str, Any]:
    """Run ticket ingestion through Supervisor → Support Resolution."""
    started = perf_counter()
    execution_id = uuid.uuid4()
    ticket_id = getattr(ticket, "id", None)

    log_execution_event(
        "workflow_started",
        user_id=user_id,
        ticket_id=ticket_id,
        workflow="ticket",
        status="started",
    )

    try:
        with execution_log_context(
            user_id=user_id,
            ticket_id=ticket_id,
            workflow="ticket",
            execution_id=execution_id,
        ):
            result = supervisor_graph.invoke(
                {
                    "db": db,
                    "user_id": user_id,
                    "execution_id": execution_id,
                    "ticket": ticket,
                    "tool_query": tool_query,
                    "draft_instructions": draft_instructions,
                    "execution_trace": [],
                }
            )
    except Exception:
        log_execution_event(
            "workflow_failed",
            user_id=user_id,
            ticket_id=ticket_id,
            workflow="ticket",
            status="failed",
        )
        raise

    log_execution_event(
        "workflow_completed",
        user_id=user_id,
        ticket_id=ticket_id,
        workflow="ticket",
        status="completed",
        elapsed_ms=(perf_counter() - started) * 1000,
    )

    resolution = dict(result.get("resolution") or {})
    resolution["execution_trace"] = result.get("execution_trace", [])
    return resolution
