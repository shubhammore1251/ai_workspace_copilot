import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ConnectorConnection(Base):
    __tablename__ = "connector_connections"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "provider",
            "purpose",
            "display_name",
            name="uq_connector_connections_user_provider_purpose_name",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    purpose: Mapped[str] = mapped_column(String(30), nullable=False, default="general", server_default="general")

    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Primary connection", server_default="Primary connection")

    toolkit_slug: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    auth_config_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    composio_user_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    connection_request_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    connected_account_id: Mapped[str | None] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
    )

    support_mailbox_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("support_mailboxes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        server_default="pending",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    last_email_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    email_page_token: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user = relationship(
        "User",
        back_populates="connector_connections",
    )
    support_mailbox = relationship("SupportMailbox", foreign_keys=[support_mailbox_id])
