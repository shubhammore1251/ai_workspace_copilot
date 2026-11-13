"""Add pending action revision reference to ticket chat executions.

Revision ID: e8b4c1d7a902
Revises: d9e7b3a1c402
Create Date: 2026-11-13
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "e8b4c1d7a902"
down_revision = ("7b2f4a9c1d60", "d9e7b3a1c402")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ticket_chat_executions",
        sa.Column(
            "revision_pending_action_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )
    op.create_foreign_key(
        "fk_ticket_chat_executions_revision_pending_action",
        "ticket_chat_executions",
        "pending_actions",
        ["revision_pending_action_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_ticket_chat_executions_revision_pending_action",
        "ticket_chat_executions",
        type_="foreignkey",
    )
    op.drop_column("ticket_chat_executions", "revision_pending_action_id")
