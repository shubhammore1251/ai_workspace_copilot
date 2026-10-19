import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


Provider = Literal["googledrive", "googlesheets", "gmail"]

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


class ConnectResponse(BaseModel):
    connection_id: uuid.UUID
    redirect_url: str
    status: ConnectionStatus


class ConnectorConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    status: str
    created_at: datetime
    updated_at: datetime


class ConnectorConnectionListResponse(BaseModel):
    connections: list[ConnectorConnectionResponse]


class ConnectorMessageResponse(BaseModel):
    message: str