"""Persist explicit tool selection on ticket conversation messages."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c8d4e2a91f70"
down_revision = "2b7f9d1c4a60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ticket_conversation_messages",
        sa.Column(
            "tool_selection",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("ticket_conversation_messages", "tool_selection")
