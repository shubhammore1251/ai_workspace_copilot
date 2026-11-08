"""Add a reliable support-ticket resolution timestamp."""

from alembic import op
import sqlalchemy as sa

revision = "1a6c9e3f8b20"
down_revision = "d2a7c9e41b60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "support_tickets",
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_support_tickets_user_resolved_at",
        "support_tickets",
        ["user_id", "resolved_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_support_tickets_user_resolved_at", table_name="support_tickets")
    op.drop_column("support_tickets", "resolved_at")
