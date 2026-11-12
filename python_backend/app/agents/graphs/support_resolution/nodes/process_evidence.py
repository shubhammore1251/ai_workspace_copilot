from __future__ import annotations
from typing import Any
from app.agents.graphs.support_resolution.services.evidence_processor import process_evidence
from app.agents.graphs.support_resolution.services.context_builder import build_knowledge_context

def run(state: dict[str, Any]) -> dict[str, Any]:
    evidence, diagnostics = process_evidence(state.get("evidence") or [], limit=8)
    knowledge_context, context_diagnostics = build_knowledge_context(evidence, max_tokens=3500)
    return {
        "evidence": evidence,
        "knowledge_context": knowledge_context,
        "evidence_diagnostics": diagnostics,
        "execution_trace": [
            {
                "node": "process_evidence",
                "status": "completed",
                **diagnostics,
                "evidence_manifest": [
                    {
                        "source_id": item.get("source_id"),
                        "file_id": item.get("file_id"),
                        "location": item.get("location"),
                        "rank": item.get("rank"),
                        "score": round(float(item.get("score") or 0.0), 8),
                        "provenance_status": item.get("provenance_status"),
                    }
                    for item in evidence
                ],
            },
            {"node": "evidence_context", "status": "completed", **context_diagnostics},
        ],
    }
