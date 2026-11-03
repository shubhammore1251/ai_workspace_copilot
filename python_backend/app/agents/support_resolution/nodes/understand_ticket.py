from __future__ import annotations
from typing import Any
from app.agents.triage.nodes import run_triage_node

def run(state: dict[str, Any]) -> dict[str, Any]:
    """Classify intent, urgency, missing information and routing signals."""
    return run_triage_node(state)
