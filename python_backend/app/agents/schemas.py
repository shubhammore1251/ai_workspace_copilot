from typing import Any, Literal

from pydantic import BaseModel, Field


class AgentResult(BaseModel):
    status: Literal["completed", "failed"]
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None
