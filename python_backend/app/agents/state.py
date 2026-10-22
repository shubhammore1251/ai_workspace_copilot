import uuid
import operator
from typing import Annotated, Any, Literal, TypedDict

from sqlalchemy.orm import Session


AgentRoute = Literal[
    "knowledge",
    "data_analyst",
    "tools_actions",
    "general",
]


class AgentState(TypedDict, total=False):
    user_id: uuid.UUID
    conversation_id: uuid.UUID
    task_id: uuid.UUID | None
    answer_general: bool
    query: str
    recent_conversation_context: str
    db: Session
    route: AgentRoute
    retrieval: dict[str, Any]
    agent_result: dict[str, Any]
    visited_agents: list[str]
    handoff_count: int
    next_route: str
    agent_results: list[dict[str, Any]]
    retrievals: list[dict[str, Any]]
    execution_trace: Annotated[list[dict[str, Any]], operator.add]
    execution: dict[str, Any]