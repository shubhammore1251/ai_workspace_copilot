from typing import Any, Literal

from pydantic import BaseModel, Field


AgentName = Literal[
    "knowledge",
    "data_analyst",
    "tools_actions",
]


class SupervisorDecision(BaseModel):
    route: Literal[
        "knowledge",
        "data_analyst",
        "tools_actions",
        "general",
    ] = Field(
        description=(
            "Choose knowledge for uploaded-document questions; "
            "data_analyst for CSV/XLSX analysis; tools_actions for "
            "requested external actions; general for ordinary questions."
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
    next_route: Literal["knowledge", "data_analyst", "done"] = Field(
        description=(
            "Choose one complementary specialist only when the request "
            "clearly needs it; otherwise choose done."
        )
    )
