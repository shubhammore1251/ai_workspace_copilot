from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from langchain_core.documents import Document


@dataclass
class RetrievalHit:
    document: Document
    score: float
    source_method: str
    rank: int | None = None
    debug: dict[str, Any] = field(default_factory=dict)

    @property
    def file_id(self) -> str | None:
        value = self.document.metadata.get("file_id")
        return str(value) if value is not None else None

    @property
    def chunk_id(self) -> str | None:
        value = self.document.metadata.get("chunk_index")
        return str(value) if value is not None else None


def normalize_filter(
    user_id: str,
    conversation_id: str,
    eligible_file_ids: list[str],
) -> dict[str, Any]:
    if not eligible_file_ids:
        return {
            "$and": [
                {"user_id": user_id},
                {"conversation_id": conversation_id},
                {"file_id": "__no_eligible_files__"},
            ]
        }

    # Workspace documents use the sentinel scope "__workspace__"; chat
    # attachments use the active conversation ID. Both remain owner-scoped.
    return {
        "$and": [
            {"user_id": user_id},
            {"conversation_id": {"$in": ["__workspace__", conversation_id]}},
            {"file_id": {"$in": eligible_file_ids}},
        ]
    }

