
from __future__ import annotations

import hashlib

from app.services.retrieval.base import RetrievalHit


def assemble_context(
    hits: list[RetrievalHit],
    *,
    max_chars: int = 12000,
) -> dict:
    """Build bounded context and stable source citations from ranked chunks."""
    if max_chars <= 0:
        return {"context": "", "sources": []}

    seen = set()
    blocks = []
    sources_by_location: dict[tuple[str, str], dict] = {}
    used = 0

    for hit in hits:
        doc = hit.document
        metadata = doc.metadata or {}
        content = doc.page_content.strip()

        identity = (
            str(metadata.get("file_id", "")),
            str(metadata.get("chunk_index", "")),
            content,
        )
        if identity in seen:
            continue
        seen.add(identity)

        filename = str(metadata.get("filename") or "Unknown file")
        location = metadata.get("page")
        if location is None:
            location = metadata.get("sheet") or metadata.get("source") or "chunk"

        citation = f"[{filename}, {location}]"
        source_material = "|".join(
            [
                str(metadata.get("file_id", "")),
                str(metadata.get("chunk_index", "")),
                str(location),
                content,
            ]
        )
        source_id = hashlib.sha256(
            source_material.encode("utf-8")
        ).hexdigest()[:20]

        block = f"{citation}\n{content}"
        remaining = max_chars - used

        if remaining <= 0:
            break
        if len(block) > remaining:
            if remaining < 80:
                break
            block = block[:remaining]

        blocks.append(block)
        used += len(block) + 2

        source = {
            "source_id": source_id,
            "file_id": str(metadata.get("file_id", "")),
            "filename": filename,
            "location": str(location),
            "citation": citation,
            "score": hit.score,
            "retrieval_method": hit.source_method,
        }
        location_identity = (source["file_id"] or filename, str(location))
        previous = sources_by_location.get(location_identity)
        if previous is None or hit.score > previous["score"]:
            sources_by_location[location_identity] = source

    return {
        "context": "\n\n".join(blocks),
        "sources": list(sources_by_location.values()),
    }
