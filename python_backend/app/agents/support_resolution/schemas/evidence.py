from __future__ import annotations
from typing import NotRequired, TypedDict

class SupportEvidence(TypedDict):
    content: str
    source: str
    file_id: str
    conversation_id: str
    location: str
    citation: str
    score: float
    rank: int
    retrieval_method: str
    source_id: NotRequired[str]
    provenance_status: NotRequired[str]

class EvidenceDiagnostics(TypedDict):
    input_count: int
    accepted_count: int
    selected_count: int
    rejected_empty_count: int
    duplicate_count: int
    source_count: int
    missing_file_id_count: int
    missing_location_count: int
    partial_provenance_count: int
