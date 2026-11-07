"""Add ticket-scoped files and pending action provenance.

Revision ID: 9f2c7b6a1d40
Revises: e71c4a9b2d30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "9f2c7b6a1d40"
down_revision: Union[str, Sequence[str], None] = "2b7f9d1c4a60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("file_records", sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("file_records", sa.Column("ticket_conversation_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("file_records", sa.Column("ticket_message_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_file_records_ticket_id", "file_records", "support_tickets", ["ticket_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_file_records_ticket_conversation_id", "file_records", "ticket_conversations", ["ticket_conversation_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_file_records_ticket_message_id", "file_records", "ticket_conversation_messages", ["ticket_message_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_file_records_ticket_scope", "file_records", ["ticket_id", "ticket_conversation_id"])
    op.add_column("ticket_chat_executions", sa.Column("attachment_file_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"))
    op.add_column("ticket_chat_executions", sa.Column("selected_connection_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("ticket_chat_executions", sa.Column("selected_action_name", sa.String(length=160), nullable=True))
    op.create_foreign_key("fk_ticket_chat_executions_selected_connection", "ticket_chat_executions", "connector_connections", ["selected_connection_id"], ["id"], ondelete="SET NULL")
    op.add_column("pending_actions", sa.Column("ticket_conversation_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("pending_actions", sa.Column("ticket_origin_message_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_pending_actions_ticket_conversation_id", "pending_actions", "ticket_conversations", ["ticket_conversation_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_pending_actions_ticket_origin_message_id", "pending_actions", "ticket_conversation_messages", ["ticket_origin_message_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_pending_actions_ticket_conversation_id", "pending_actions", ["ticket_conversation_id"])
    op.create_index("ix_pending_actions_ticket_origin_message_id", "pending_actions", ["ticket_origin_message_id"])


def downgrade() -> None:
    op.drop_constraint("fk_ticket_chat_executions_selected_connection", "ticket_chat_executions", type_="foreignkey")
    op.drop_column("ticket_chat_executions", "selected_action_name")
    op.drop_column("ticket_chat_executions", "selected_connection_id")
    op.drop_column("ticket_chat_executions", "attachment_file_ids")
    op.drop_index("ix_pending_actions_ticket_origin_message_id", table_name="pending_actions")
    op.drop_index("ix_pending_actions_ticket_conversation_id", table_name="pending_actions")
    op.drop_constraint("fk_pending_actions_ticket_origin_message_id", "pending_actions", type_="foreignkey")
    op.drop_constraint("fk_pending_actions_ticket_conversation_id", "pending_actions", type_="foreignkey")
    op.drop_column("pending_actions", "ticket_origin_message_id")
    op.drop_column("pending_actions", "ticket_conversation_id")
    op.drop_index("ix_file_records_ticket_scope", table_name="file_records")
    op.drop_constraint("fk_file_records_ticket_message_id", "file_records", type_="foreignkey")
    op.drop_constraint("fk_file_records_ticket_conversation_id", "file_records", type_="foreignkey")
    op.drop_constraint("fk_file_records_ticket_id", "file_records", type_="foreignkey")
    op.drop_column("file_records", "ticket_message_id")
    op.drop_column("file_records", "ticket_conversation_id")
    op.drop_column("file_records", "ticket_id")
