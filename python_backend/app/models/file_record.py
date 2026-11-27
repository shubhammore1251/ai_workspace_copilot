import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    JSON,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

from sqlalchemy import Index


class FileRecord(Base):
    __tablename__ = "file_records"

    __table_args__ = (
        UniqueConstraint(
            "storage_key",
            name="uq_file_records_storage_key",
        ),
        Index("ix_file_records_conversation_id", "conversation_id"),
        Index("ix_file_records_role_type", "file_role", "artifact_type"),
        Index("ix_file_records_message_id", "message_id"),
        Index("ix_file_records_ticket_scope", "ticket_id", "ticket_conversation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=True,
        index=False,
    )

    # Ticket Assistant files are isolated from Global Chat conversations.
    ticket_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("support_tickets.id", ondelete="CASCADE"),
        nullable=True,
        index=False,
    )
    ticket_conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ticket_conversations.id", ondelete="CASCADE"),
        nullable=True,
        index=False,
    )
    ticket_message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ticket_conversation_messages.id", ondelete="SET NULL"),
        nullable=True,
        index=False,
    )

    # File lifecycle and provenance. Existing uploads default to user-owned source files.
    file_role: Mapped[str] = mapped_column(
        String(32), nullable=False, default="upload", server_default="upload"
    )
    created_by_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="user", server_default="user"
    )
    artifact_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="source_data", server_default="source_data"
    )
    # The message that uploaded this file or returned this generated artifact.
    # Nullable because upload and message creation are separate API operations.
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("messages.id", ondelete="SET NULL"),
        nullable=True,
    )
    artifact_metadata: Mapped[dict] = mapped_column(
        "metadata", JSON, nullable=False, default=dict, server_default="{}"
    )

    # Original filename displayed to the user.
    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # B2 object key, e.g. <user-id>/<file-uuid>.pdf.
    # This is not a public URL.
    storage_key: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    extension: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    content_type: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # pending -> processing -> completed / failed
    ingestion_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    # active -> pending (deletion requested)
    deletion_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        server_default="active",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Dedicated worker activity clock. Unlike updated_at, this is changed only
    # by ingestion lifecycle/progress updates and the worker heartbeat.
    last_ingestion_heartbeat: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
