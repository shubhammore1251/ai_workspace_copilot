from __future__ import annotations
from typing import Any
from app.agents.graphs.support_resolution.services.query_rewriter import build_ticket_queries
from app.agents.graphs.support_resolution.services.retrieval_service import retrieve_ticket_knowledge

def run(state: dict[str, Any]) -> dict[str, Any]:
    """Create deterministic ticket queries and retrieve owner-scoped policy evidence."""
    queries = build_ticket_queries(state.get("ticket") or {})
    operator_query = str(state.get("operator_query") or "").strip()
    if operator_query and operator_query.lower() not in {item.lower() for item in queries}:
        queries = [*queries[:2], operator_query[:1000]][:3]
    result = retrieve_ticket_knowledge({**state, "retrieval_queries": queries})
    return {
        **result,
        "retrieval_queries": queries,
        "execution_trace": [
            {"node": "query_rewrite", "status": "completed", "query_count": len(queries),
             "query_character_counts": [len(query) for query in queries]},
            *result.get("execution_trace", []),
        ],
    }
