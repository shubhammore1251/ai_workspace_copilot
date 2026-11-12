from __future__ import annotations
from typing import Any
from app.agents.graphs.support_resolution.services.context_builder import build_generation_context, prepare_resolution_context

def run(state: dict[str, Any]) -> dict[str, Any]:
    prepared = prepare_resolution_context(state)
    base_context = dict(prepared.get("prepared_context") or {})
    if state.get("tool_result") is not None:
        base_context["operational_lookup"] = state["tool_result"]
    context, diagnostics = build_generation_context(base_context)
    return {
        **prepared,
        "prepared_context": context,
        "execution_trace": [
            *prepared.get("execution_trace", []),
            {"node": "build_context", "status": "completed", **diagnostics},
        ],
    }
