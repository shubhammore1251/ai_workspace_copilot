import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, EmailStr, field_validator


Provider = Literal["gmail", "slack", "hubspot", "trello", "zendesk"]

ConnectionStatus = Literal[
    "pending",
    "connected",
    "failed",
    "disconnected",
]


class ConnectorInfo(BaseModel):
    provider: Provider
    name: str
    logo_url: str
    toolkit_slug: str
    configured: bool
    status: Literal["active", "inactive", "unavailable"] = "active"
    available_to_use: bool = True
    is_implemented: bool = True


class ConnectRequest(BaseModel):
    support_mailbox_id: uuid.UUID | None = None
    purpose: Literal["support_inbound", "outbound_email", "general"] = "general"
    display_name: str = Field(
        default="Primary connection", min_length=2, max_length=120
    )

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(cls, value: str) -> str:
        value = value.strip()
        if not 2 <= len(value) <= 120:
            raise ValueError(
                "Connection name must contain between 2 and 120 characters"
            )
        return value


class ConnectResponse(BaseModel):
    connection_id: uuid.UUID
    redirect_url: str
    status: ConnectionStatus


class ConnectorConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    purpose: str
    display_name: str
    status: str
    support_mailbox_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class ConnectorConnectionListResponse(BaseModel):
    connections: list[ConnectorConnectionResponse]


class ConnectorMessageResponse(BaseModel):
    message: str


class SupportMailboxCreate(BaseModel):
    support_email: EmailStr
    subject_keywords: list[str] = Field(default_factory=list, max_length=20)
    batch_size: int = Field(default=15, ge=10, le=20)

    @field_validator("support_email", mode="before")
    @classmethod
    def trim_support_email(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class SupportMailboxUpdate(BaseModel):
    support_email: EmailStr | None = None
    subject_keywords: list[str] | None = Field(default=None, max_length=20)
    batch_size: int | None = Field(default=None, ge=10, le=20)
    is_enabled: bool | None = None

    @field_validator("support_email", mode="before")
    @classmethod
    def trim_support_email(cls, value: str | None) -> str | None:
        return value.strip() if isinstance(value, str) else value


class SupportMailboxResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    support_email: EmailStr
    subject_keywords: list[str]
    batch_size: int
    is_enabled: bool
    created_at: datetime
    updated_at: datetime
