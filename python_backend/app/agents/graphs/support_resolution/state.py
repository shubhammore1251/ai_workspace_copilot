from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from sqlalchemy.orm import Session


class ResolutionState(TypedDict, total=False):
    db: Session | None
    user_id: Any
    execution_id: Any
    conversation_id: Any
    operator_query: str | None
    ticket: dict[str, Any]
    triage: dict[str, Any]
    customer_history: dict[str, Any]
    duplicate_of: str | None
    retrieval_queries: list[str]
    knowledge_context: str
    evidence: list[dict[str, Any]]
    evidence_diagnostics: dict[str, Any]
    tool_query: str | None
    draft_instructions: str | None
    tool_result: dict[str, Any] | None
    resolution: dict[str, Any]
    prepared_context: dict[str, Any]
    recommended_action: str
    action_reason: str
    draft_response: str | None
    draft_status: str
    draft_error: str | None
    draft_max_characters: int
    response_evaluation: dict[str, Any]
    execution_trace: Annotated[list[dict[str, Any]], operator.add]
