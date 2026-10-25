"""add support tickets"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision: str = "4d8f2a6c9b10"
down_revision: Union[str, Sequence[str], None] = "7c1d4e8a2b90"
branch_labels = None
depends_on = None
def upgrade() -> None:
    op.create_table("support_tickets", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False), sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("customer_email", sa.String(320)), sa.Column("subject", sa.String(300), nullable=False), sa.Column("body", sa.Text(), nullable=False), sa.Column("source", sa.String(30), server_default="portal", nullable=False), sa.Column("status", sa.String(30), server_default="open", nullable=False), sa.Column("category", sa.String(50)), sa.Column("priority", sa.String(20), server_default="normal", nullable=False), sa.Column("triage", postgresql.JSONB()), sa.Column("resolution", postgresql.JSONB()), sa.Column("duplicate_of", postgresql.UUID(as_uuid=True), sa.ForeignKey("support_tickets.id", ondelete="SET NULL")), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False))
    op.create_index("ix_support_tickets_user_id", "support_tickets", ["user_id"])
    op.create_index("ix_support_tickets_customer_email", "support_tickets", ["customer_email"])
    op.create_index("ix_support_tickets_status", "support_tickets", ["status"])
    op.create_index("ix_support_tickets_user_status_created", "support_tickets", ["user_id", "status", "created_at"])
def downgrade() -> None:
    op.drop_table("support_tickets")
