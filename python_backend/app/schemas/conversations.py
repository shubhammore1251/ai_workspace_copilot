import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.files import FileMetadataResponse


ConversationTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]
MessageContent = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=10000),
]


class ConversationCreate(BaseModel):
    title: ConversationTitle = "New chat"


class ConversationTitleUpdate(BaseModel):
    title: ConversationTitle


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    total: int


class MessageCreate(BaseModel):
    content: MessageContent
    file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    selected_connection_id: uuid.UUID | None = None
    selected_action_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)] | None = None

    @model_validator(mode="after")
    def validate_tool_selection(self):
        if self.selected_action_name and not self.selected_connection_id:
            raise ValueError("An operation requires a selected integration.")
        return self


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    created_at: datetime
    tool_selection: dict[str, Any] | None = None
    files: list[FileMetadataResponse] = Field(default_factory=list)
    artifacts: list[FileMetadataResponse] = Field(default_factory=list)


class MessageListResponse(BaseModel):
    items: list[MessageResponse]
    total: int


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = Field(default_factory=list)


class SourceCitation(BaseModel):
    """Citation from an uploaded document or a public web source."""

    model_config = ConfigDict(extra="ignore")

    # Document citation fields. Optional for web citations.
    file_id: str | None = None
    filename: str | None = None
    location: str | None = None
    citation: str | None = None
    score: float | None = None
    retrieval_method: str | None = None

    # Web citation fields.
    source: str | None = None
    url: str | None = None
    title: str | None = None


class ExecutionTool(BaseModel):
    name: str
    status: str
    details: dict[str, Any] = Field(default_factory=dict)


class AgentExecution(BaseModel):
    name: str
    status: str
    tools: list[ExecutionTool] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_legacy_tool_entries(cls, value: Any) -> Any:
        """Accept historical execution traces that stored tool names as strings."""
        if not isinstance(value, dict):
            return value

        tools = value.get("tools")
        if not isinstance(tools, list):
            return value

        normalized_tools = []
        for tool in tools:
            if isinstance(tool, str):
                normalized_tools.append(
                    {
                        "name": tool,
                        "status": str(value.get("status") or "unknown"),
                        "details": {},
                    }
                )
            else:
                normalized_tools.append(tool)

        return {**value, "tools": normalized_tools}


class ExecutionMetadata(BaseModel):
    status: str = "completed"
    agents: list[AgentExecution] = Field(default_factory=list)
    final_agent: str | None = None
    events: list[dict[str, Any]] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    model_calls: int | None = None
    # Present when the assistant response requires an in-chat approval card.
    pending_action: dict[str, Any] | None = None


class ChatTurnResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse
    citations: list[SourceCitation] = Field(default_factory=list)
    execution: ExecutionMetadata = Field(default_factory=ExecutionMetadata)


class ChatExecutionAcceptedResponse(BaseModel):
    execution_id: uuid.UUID
    conversation_id: uuid.UUID
    status: str
    user_message: MessageResponse
    created_at: datetime


class ChatExecutionStatusResponse(BaseModel):
    execution_id: uuid.UUID
    conversation_id: uuid.UUID
    status: str
    user_message: MessageResponse
    assistant_message: MessageResponse | None = None
    citations: list[SourceCitation] = Field(default_factory=list)
    execution: ExecutionMetadata | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ChatExecutionListResponse(BaseModel):
    items: list[ChatExecutionStatusResponse] = Field(default_factory=list)
    total: int
