from __future__ import annotations

import hashlib
from typing import Any


def process_evidence(items: list[dict[str, Any]], *, limit: int = 8) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Validate, normalize and deduplicate retrieved evidence while retaining provenance."""
    accepted: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    rejected_empty = 0
    duplicates = 0
    missing_file_id = 0
    missing_location = 0
    for item in items:
        content = str(item.get("content") or "").strip()
        if not content:
            rejected_empty += 1
            continue
        file_id = str(item.get("file_id") or "")
        location = str(item.get("location") or "")
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        identity = (file_id, location, digest)
        if identity in seen:
            duplicates += 1
            continue
        seen.add(identity)
        if not file_id:
            missing_file_id += 1
        if not location:
            missing_location += 1
        source = str(item.get("source") or "Workspace document")
        citation = str(item.get("citation") or "[Workspace document]")
        normalized = {
            **item,
            "content": content[:5000],
            "source": source,
            "citation": citation,
            "score": float(item.get("score") or 0.0),
            "rank": int(item.get("rank") or len(accepted) + 1),
            "provenance_status": "complete" if file_id and location and citation else "partial",
            "source_id": hashlib.sha256(
                f"{file_id}|{location}|{digest}".encode("utf-8")
            ).hexdigest()[:20],
        }
        accepted.append(normalized)
    accepted.sort(key=lambda item: (item["rank"], -item["score"]))
    selected = accepted[:max(0, limit)]
    return selected, {
        "input_count": len(items),
        "accepted_count": len(accepted),
        "selected_count": len(selected),
        "rejected_empty_count": rejected_empty,
        "duplicate_count": duplicates,
        "source_count": len({item["file_id"] or item["source"] for item in selected}),
        "missing_file_id_count": missing_file_id,
        "missing_location_count": missing_location,
        "partial_provenance_count": sum(item["provenance_status"] == "partial" for item in selected),
    }
