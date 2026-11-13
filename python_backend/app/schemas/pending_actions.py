from datetime import datetime
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


PendingActionStatus = Literal[
    "pending_approval",
    "approved",
    "denied",
    "executing",
    "executed",
    "failed",
    "expired",
]


class PendingActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    conversation_id: UUID | None
    origin_message_id: UUID | None = None
    ticket_conversation_id: UUID | None = None
    ticket_origin_message_id: UUID | None = None
    connector_connection_id: UUID
    provider: str
    tool_name: str
    operation_type: str
    summary: str
    arguments: dict[str, Any]
    arguments_sha256: str
    status: PendingActionStatus
    requested_at: datetime
    expires_at: datetime
    approved_at: datetime | None = None
    denied_at: datetime | None = None
    executed_at: datetime | None = None
    result: dict[str, Any] | None = None
    error_code: str | None = None


class PendingActionDecisionResponse(BaseModel):
    action: PendingActionResponse
    message: str
    # Persisted in and returned for the same conversation as the original request.
    assistant_message: dict[str, Any] | None = None


class PendingActionApprovalRequest(BaseModel):
    expected_arguments_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")



class PendingActionRevisionRequest(BaseModel):
    expected_arguments_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    arguments: dict[str, Any]
