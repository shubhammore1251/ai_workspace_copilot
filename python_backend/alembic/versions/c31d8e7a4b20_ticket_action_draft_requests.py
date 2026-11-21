"""Persist structured Ticket Assistant draft requests.

Revision ID: c31d8e7a4b20
Revises: e8b4c1d7a902
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c31d8e7a4b20"
down_revision = "e8b4c1d7a902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ticket_chat_executions",
        sa.Column("draft_request", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("ticket_chat_executions", "draft_request")
