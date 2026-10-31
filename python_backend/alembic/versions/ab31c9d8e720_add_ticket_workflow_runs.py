"""add persistent support ticket workflow runs

Revision ID: ab31c9d8e720
Revises: 6b2e8f4a1c90
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "ab31c9d8e720"
down_revision = "6b2e8f4a1c90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ticket_workflow_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(30), server_default="queued", nullable=False),
        sa.Column("stages", postgresql.JSONB(), nullable=False),
        sa.Column("error_message", sa.String(2000)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_ticket_workflow_runs_user_created", "ticket_workflow_runs", ["user_id", "created_at"])
    op.create_index("ix_ticket_workflow_runs_ticket_created", "ticket_workflow_runs", ["ticket_id", "created_at"])


def downgrade() -> None:
    op.drop_table("ticket_workflow_runs")
