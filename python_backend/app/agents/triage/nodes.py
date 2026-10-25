from __future__ import annotations

from typing import Any

from app.agents.triage.agent import run_triage_agent


def run_triage_node(state: dict[str, Any]) -> dict[str, Any]:
    """LangGraph node adapter for the ticket triage specialist."""
    ticket = state["ticket"]
    result = run_triage_agent(
        subject=str(ticket.get("subject", "")),
        body=str(ticket.get("body", "")),
        existing=state.get("triage"),
    )
    return {
        "triage": result["triage"],
        "execution_trace": [result["execution_trace"]],
    }
