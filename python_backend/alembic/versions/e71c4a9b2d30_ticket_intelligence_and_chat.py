"""Add persisted ticket intelligence and ticket-scoped conversations.

Revision ID: e71c4a9b2d30
Revises: 0a19b39b68d9, d9e7b3a1c402
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e71c4a9b2d30"
down_revision: Union[str, Sequence[str], None] = ("0a19b39b68d9", "d9e7b3a1c402")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ticket_intelligence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_email", sa.String(length=320), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("facts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("investigation", sa.Text(), nullable=True),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("policy_references", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("ticket_id", name="uq_ticket_intelligence_ticket_id"),
    )
    op.create_index("ix_ticket_intelligence_ticket_id", "ticket_intelligence", ["ticket_id"])
    op.create_index("ix_ticket_intelligence_user_id", "ticket_intelligence", ["user_id"])
    op.create_index("ix_ticket_intelligence_user_customer", "ticket_intelligence", ["user_id", "customer_email"])

    op.create_table(
        "ticket_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=200), server_default="Ticket conversation", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_ticket_conversations_ticket_id", "ticket_conversations", ["ticket_id"])
    op.create_index("ix_ticket_conversations_user_id", "ticket_conversations", ["user_id"])
    op.create_index("ix_ticket_conversations_user_ticket", "ticket_conversations", ["user_id", "ticket_id"])

    op.create_table(
        "ticket_conversation_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ticket_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("citations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_ticket_conversation_messages_conversation_id", "ticket_conversation_messages", ["conversation_id"])
    op.create_index("ix_ticket_conversation_messages_created", "ticket_conversation_messages", ["conversation_id", "created_at"])

    op.create_table(
        "ticket_external_identifiers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("external_id", sa.String(length=500), nullable=False),
        sa.Column("normalized_id", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("user_id", "provider", "normalized_id", name="uq_ticket_external_identifier_owner_provider_id"),
    )
    op.create_index("ix_ticket_external_identifiers_ticket_id", "ticket_external_identifiers", ["ticket_id"])
    op.create_index("ix_ticket_external_identifiers_user_id", "ticket_external_identifiers", ["user_id"])
    op.create_index("ix_ticket_external_identifiers_owner_normalized", "ticket_external_identifiers", ["user_id", "normalized_id"])


def downgrade() -> None:
    op.drop_table("ticket_external_identifiers")
    op.drop_table("ticket_conversation_messages")
    op.drop_table("ticket_conversations")
    op.drop_table("ticket_intelligence")
