import uuid
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, EmailStr, ConfigDict

class TicketCreate(BaseModel):
    customer_email: EmailStr | None = None
    subject: str = Field(min_length=3, max_length=300)
    body: str = Field(min_length=5, max_length=20000)
    source: Literal["portal", "email", "slack", "teams", "api"] = "portal"
    category: str | None = Field(default=None, min_length=1, max_length=50)
    priority: Literal["normal", "high", "urgent"] | None = None

class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    customer_email: str | None
    subject: str
    body: str
    source: str
    status: str
    category: str | None
    priority: str
    triage: dict[str, Any] | None
    resolution: dict[str, Any] | None
    duplicate_of: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

class TicketListResponse(BaseModel):
    items: list[TicketResponse]
    total: int
