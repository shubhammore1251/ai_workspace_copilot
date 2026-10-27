from typing import Any, Literal
from pydantic import BaseModel, Field


AgentName = Literal[
    "knowledge",
    "tools_actions",
]


class SupervisorDecision(BaseModel):
    route: Literal[
        "knowledge",
        "tools_actions",
        "general",
        "out_of_scope",
    ] = Field(
        description=(
            "Choose knowledge for uploaded workspace documents and public-web "
            "evidence; tools_actions for requested external actions; "
            "general for ordinary questions; out_of_scope for requests unrelated to supported capabilities."
        )
    )


class AgentResult(BaseModel):
    status: Literal[
        "completed",
        "needs_approval",
        "failed",
    ]
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


class SupervisorReview(BaseModel):
    next_route: Literal["knowledge", "general", "done"] = Field(
        description=(
            "Choose knowledge as one complementary specialist "
            "only when the request clearly needs it; otherwise choose done."
        )
    )