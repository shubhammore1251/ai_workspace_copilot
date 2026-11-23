"""Add security incident monitoring."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = "a91c7e4d2b60"
down_revision = "d4f8a2c91b70"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "security_incidents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("support_tickets.id", ondelete="SET NULL"), nullable=True),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("detection_source", sa.String(60), nullable=False),
        sa.Column("detection_reason", sa.Text(), nullable=False),
        sa.Column("message_hash", sa.String(64), nullable=False),
        sa.Column("sanitized_excerpt", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="new"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_security_incidents_created_at", "security_incidents", ["created_at"])
    op.create_index("ix_security_incidents_category_created", "security_incidents", ["category", "created_at"])
    op.create_index("ix_security_incidents_severity_created", "security_incidents", ["severity", "created_at"])
    op.create_index("ix_security_incidents_status_created", "security_incidents", ["status", "created_at"])

def downgrade() -> None:
    op.drop_table("security_incidents")
