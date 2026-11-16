import uuid
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, field_validator
from urllib.parse import urlparse
import ipaddress


class IntegrationCredentialCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not 2 <= len(value) <= 120:
            raise ValueError("Credential name must contain between 2 and 120 characters")
        return value


class IntegrationCredentialCreated(BaseModel):
    id: uuid.UUID
    name: str
    client_id: str
    client_secret: str
    signing_instructions: str
    created_at: datetime


class IntegrationCredentialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    client_id: str
    status: str
    created_at: datetime
    revoked_at: datetime | None
    last_used_at: datetime | None


class WebhookTicketPayload(BaseModel):
    external_ticket_id: str = Field(min_length=1, max_length=300)
    customer_email: str | None = Field(default=None, max_length=320)
    subject: str = Field(min_length=3, max_length=300)
    body: str = Field(min_length=5, max_length=20000)
    source: str = Field(default="webhook", pattern="^(webhook|api|dataset)$", max_length=30)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    priority: str | None = Field(default=None, pattern="^(normal|high|urgent)$")
    callback_url: str | None = Field(default=None, min_length=10, max_length=2048)

    @field_validator("callback_url")
    @classmethod
    def validate_callback_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        parsed = urlparse(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            raise ValueError(
                "callback_url must be an HTTPS URL without embedded credentials"
            )
        hostname = parsed.hostname.rstrip(".").lower()
        if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(
            ".local"
        ):
            raise ValueError("callback_url cannot target a local host")
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError(
                "callback_url cannot target a private or reserved IP address"
            )
        return value.strip()


class WebhookIngestResponse(BaseModel):
    status: str
    ticket_id: uuid.UUID | None = None
    reason: str | None = None
