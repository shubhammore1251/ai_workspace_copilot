import uuid
import operator
from typing import Annotated, Any, Literal, TypedDict

from sqlalchemy.orm import Session


AgentRoute = Literal[
    "knowledge",
    "tools_actions",
    "general",
    "support_resolution",
]


class AgentState(TypedDict, total=False):
    user_id: uuid.UUID
    conversation_id: uuid.UUID
    answer_general: bool
    query: str
    attachment_file_ids: list[str]
    recent_conversation_context: str
    db: Session
    route: AgentRoute

    # Support-ticket workflow fields
    workflow_type: str
    support_ticket: Any
    support_triage: dict[str, Any]
    support_customer_history: dict[str, Any]
    support_duplicate_of: Any
    support_tool_query: str | None
    support_operator_query: str | None
    support_resolution: dict[str, Any]

    retrieval: dict[str, Any]
    agent_result: dict[str, Any]
    visited_agents: list[str]
    handoff_count: int
    next_route: str
    agent_results: list[dict[str, Any]]
    retrievals: list[dict[str, Any]]
    execution_trace: Annotated[list[dict[str, Any]], operator.add]
    execution: dict[str, Any]