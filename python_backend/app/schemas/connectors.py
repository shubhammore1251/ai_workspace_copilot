import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Provider = Literal[
    "gmail",
    "googlesheets",
    "googledrive",
    "trello",
    "microsoft_teams",
    "jira",
    "googlecalendar",
    "slack",
    "outlook",
    "notion",
    "hubspot",
    "zendesk",
]

ConnectionStatus = Literal[
    "pending",
    "connected",
    "failed",
    "disconnected",
]


class ConnectorInfo(BaseModel):
    provider: Provider
    name: str
    toolkit_slug: str
    configured: bool


class ConnectRequest(BaseModel):
    purpose: Literal["support_inbound", "outbound_email", "general"] = "general"
    display_name: str = Field(default="Primary connection", min_length=2, max_length=120)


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
    created_at: datetime
    updated_at: datetime


class ConnectorConnectionListResponse(BaseModel):
    connections: list[ConnectorConnectionResponse]


class ConnectorMessageResponse(BaseModel):
    message: str