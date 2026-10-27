# import uuid
# from datetime import datetime
# from typing import Annotated, Any

# from pydantic import BaseModel, ConfigDict, Field, StringConstraints


# ConversationTitle = Annotated[
#     str,
#     StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
# ]
# MessageContent = Annotated[
#     str,
#     StringConstraints(strip_whitespace=True, min_length=1, max_length=10000),
# ]


# class ConversationCreate(BaseModel):
#     title: ConversationTitle = "New conversation"


# class ConversationResponse(BaseModel):
#     model_config = ConfigDict(from_attributes=True)

#     id: uuid.UUID
#     title: str
#     created_at: datetime
#     updated_at: datetime


# class ConversationListResponse(BaseModel):
#     items: list[ConversationResponse]
#     total: int


# class MessageCreate(BaseModel):
#     content: MessageContent


# class MessageResponse(BaseModel):
#     model_config = ConfigDict(from_attributes=True)

#     id: uuid.UUID
#     conversation_id: uuid.UUID
#     role: str
#     content: str
#     created_at: datetime


# class MessageListResponse(BaseModel):
#     items: list[MessageResponse]
#     total: int


# class ConversationDetailResponse(ConversationResponse):
#     messages: list[MessageResponse] = Field(default_factory=list)


# class SourceCitation(BaseModel):
#     file_id: str
#     filename: str
#     location: str
#     citation: str
#     score: float
#     retrieval_method: str


# class ExecutionTool(BaseModel):
#     name: str
#     status: str
#     details: dict[str, Any] = Field(default_factory=dict)


# class AgentExecution(BaseModel):
#     name: str
#     status: str
#     tools: list[ExecutionTool] = Field(default_factory=list)


# class ExecutionMetadata(BaseModel):
#     status: str = "completed"
#     agents: list[AgentExecution] = Field(default_factory=list)
#     final_agent: str | None = None
#     events: list[dict[str, Any]] = Field(default_factory=list)
#     model_calls: int | None = None


# class ChatTurnResponse(BaseModel):
#     user_message: MessageResponse
#     assistant_message: MessageResponse
#     citations: list[SourceCitation] = Field(default_factory=list)
#     execution: ExecutionMetadata = Field(
#         default_factory=ExecutionMetadata
#     )

import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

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
    title: ConversationTitle = "New conversation"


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


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    created_at: datetime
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


class ExecutionMetadata(BaseModel):
    status: str = "completed"
    agents: list[AgentExecution] = Field(default_factory=list)
    final_agent: str | None = None
    events: list[dict[str, Any]] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    model_calls: int | None = None


class ChatTurnResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse
    citations: list[SourceCitation] = Field(default_factory=list)
    execution: ExecutionMetadata = Field(
        default_factory=ExecutionMetadata
    )