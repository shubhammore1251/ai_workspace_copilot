from __future__ import annotations

from app.services.retrieval.base import RetrievalHit


def assemble_context(hits: list[RetrievalHit], *, max_chars: int = 12000) -> dict:
    """Build bounded context and stable source citations from ranked chunks."""
    if max_chars <= 0:
        return {"context": "", "sources": []}

    seen = set()
    blocks = []
    sources = []
    used = 0

    for hit in hits:
        doc = hit.document
        metadata = doc.metadata or {}
        identity = (
            str(metadata.get("file_id", "")),
            str(metadata.get("chunk_index", "")),
            doc.page_content,
        )
        if identity in seen:
            continue
        seen.add(identity)

        filename = str(metadata.get("filename") or "Unknown file")
        location = metadata.get("page")
        if location is None:
            location = metadata.get("sheet") or metadata.get("source") or "chunk"
        citation = f"[{filename}, {location}]"
        block = f"{citation}\n{doc.page_content.strip()}"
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
            "file_id": str(metadata.get("file_id", "")),
            "filename": filename,
            "location": str(location),
            "citation": citation,
            "score": hit.score,
            "retrieval_method": hit.source_method,
        }
        if source not in sources:
            sources.append(source)

    return {"context": "\n\n".join(blocks), "sources": sources}
