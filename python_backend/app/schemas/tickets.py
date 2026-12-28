import uuid
from datetime import datetime
from typing import Any, Literal
from pydantic import (
    BaseModel,
    Field,
    EmailStr,
    ConfigDict,
    computed_field,
    field_serializer,
)
from app.services.resolution_insights import public_resolution


class TicketCreate(BaseModel):
    customer_email: EmailStr | None = None
    subject: str = Field(min_length=3, max_length=300)
    body: str = Field(min_length=5, max_length=20000)
    source: Literal["portal", "email", "slack", "teams", "api"] = "portal"
    category: str | None = Field(default=None, min_length=1, max_length=50)
    priority: Literal["normal", "high", "urgent"] | None = None


class TicketDeliveryInfo(BaseModel):
    channel: Literal["gmail_thread", "webhook_callback", "unconfigured"]
    available: bool
    label: str
    description: str
    status: str
    status_label: str
    mode: str | None = None
    attempted_at: str | None = None
    delivered_at: str | None = None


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

    @field_serializer("resolution")
    def serialize_resolution(
        self, value: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        return public_resolution(value)

    @computed_field
    @property
    def resolution_insights(self) -> dict[str, Any] | None:
        resolution = self.resolution or {}
        insights = resolution.get("resolution_insights")
        return insights if isinstance(insights, dict) else None

    # Used only to derive safe delivery details; never serialized to clients.
    source_metadata: dict[str, Any] | None = Field(default=None, exclude=True)
    duplicate_of: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def messages(self) -> list[dict[str, str]]:
        return [
            {"from": m["from"], "text": m["text"], "at": m["at"]}
            for m in (self.source_metadata or {}).get("messages") or []
        ]

    @computed_field
    @property
    def delivery(self) -> TicketDeliveryInfo:
        metadata = self.source_metadata or {}
        resolution = self.resolution or {}
        source = (self.source or "").lower()
        if (
            source in {"webhook", "api"}
            and str(metadata.get("callback_url") or "").strip()
        ):
            channel = "webhook_callback"
            available = True
            label = "Webhook callback"
            description = "Approving sends the reviewed response to the configured webhook callback."
        elif source == "web_form" and not metadata.get("thread_id"):
            channel = "gmail_thread"
            available = bool(self.customer_email)
            label = "Email from your support inbox"
            description = "Approving emails the reviewed response from your connected support inbox."
        elif source in {"email", "web_form"} and all(
            str(metadata.get(key) or "").strip()
            for key in (
                "thread_id",
                "connector_connection_id",
                "connected_account_id",
                "support_email",
            )
        ):
            channel = "gmail_thread"
            available = True
            label = "Original email conversation"
            description = "Approving sends the reviewed response as a reply in the original support email conversation."
        elif source == "hubspot":
            channel = "unconfigured"
            available = False
            label = "No customer conversation linked"
            description = (
                "This HubSpot ticket has no linked customer conversation, so a public "
                "reply cannot be sent from here. Use Ticket Assistant to add an internal "
                "note to the HubSpot ticket activity timeline."
            )
        else:
            channel = "unconfigured"
            available = False
            label = "Delivery not configured"
            description = "No supported delivery destination is configured for this ticket. Configure its delivery destination before sending."

        status = str(resolution.get("email_send_status") or "not_sent")
        status_labels = {
            "not_sent": "Not sent",
            "sending": "Sending",
            "sent": "Sent",
            "failed": "Failed",
            "unknown": "Delivery unconfirmed",
        }
        return TicketDeliveryInfo(
            channel=channel,
            available=available,
            label=label,
            description=description,
            status=status,
            status_label=status_labels.get(status, status.replace("_", " ").title()),
            mode=(
                str(resolution.get("email_send_mode"))
                if resolution.get("email_send_mode")
                else None
            ),
            attempted_at=(
                str(resolution.get("email_send_attempted_at"))
                if resolution.get("email_send_attempted_at")
                else None
            ),
            delivered_at=(
                str(resolution.get("email_sent_at"))
                if resolution.get("email_sent_at")
                else None
            ),
        )


class TicketListResponse(BaseModel):
    items: list[TicketResponse]
    total: int
