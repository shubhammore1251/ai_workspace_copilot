"""Persist chat tool selection and pending-action origin message."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "d9e7b3a1c402"
down_revision = "ab31c9d8e720"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("messages", sa.Column("tool_selection", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("pending_actions", sa.Column("origin_message_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_pending_actions_origin_message_id_messages", "pending_actions", "messages", ["origin_message_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_pending_actions_origin_message_id", "pending_actions", ["origin_message_id"])

def downgrade() -> None:
    op.drop_index("ix_pending_actions_origin_message_id", table_name="pending_actions")
    op.drop_constraint("fk_pending_actions_origin_message_id_messages", "pending_actions", type_="foreignkey")
    op.drop_column("pending_actions", "origin_message_id")
    op.drop_column("messages", "tool_selection")
