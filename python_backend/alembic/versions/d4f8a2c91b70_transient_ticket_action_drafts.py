"""Allow transient ticket action drafts without conversation messages.

Revision ID: d4f8a2c91b70
Revises: c31d8e7a4b20
"""
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d4f8a2c91b70"
down_revision = "c31d8e7a4b20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "ticket_chat_executions",
        "user_message_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )


def downgrade() -> None:
    # Draft executions must be completed/removed before downgrading.
    op.alter_column(
        "ticket_chat_executions",
        "user_message_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
