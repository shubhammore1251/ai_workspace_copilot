"""Associate file records with the chat message that uploaded or generated them."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "7c1d4e8a2b90"
down_revision: Union[str, Sequence[str], None] = "2a9d4f7c1e60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("file_records", sa.Column("message_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_file_records_message_id", "file_records", "messages",
        ["message_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("ix_file_records_message_id", "file_records", ["message_id"], unique=False)
    # Upload and message creation are separate API calls. For historical records,
    # associate each upload/artifact with the nearest following message in its
    # conversation when that relationship can be inferred from timestamps.
    op.execute("""
        UPDATE file_records AS f
        SET message_id = (
            SELECT m.id FROM messages AS m
            WHERE m.conversation_id = f.conversation_id
              AND m.role = 'user'
              AND m.created_at >= f.created_at
            ORDER BY m.created_at ASC, m.id ASC
            LIMIT 1
        )
        WHERE f.message_id IS NULL
          AND f.file_role IN ('upload', 'cloud_import')
          AND f.conversation_id IS NOT NULL
    """)
    op.execute("""
        UPDATE file_records AS f
        SET message_id = (
            SELECT m.id FROM messages AS m
            WHERE m.conversation_id = f.conversation_id
              AND m.role = 'assistant'
              AND m.created_at >= f.created_at
            ORDER BY m.created_at ASC, m.id ASC
            LIMIT 1
        )
        WHERE f.message_id IS NULL
          AND f.file_role = 'generated_artifact'
          AND f.conversation_id IS NOT NULL
    """)
    # Preserve the source-file link in JSON metadata before removing the
    # self-referential column. This is provenance, not the message association.
    op.execute("""
        UPDATE file_records
        SET metadata = (COALESCE(metadata, '{}'::json)::jsonb || jsonb_build_object('source_file_id', parent_file_id::text))::json
        WHERE parent_file_id IS NOT NULL
    """)
    op.drop_constraint("fk_file_records_parent_file_id", "file_records", type_="foreignkey")
    op.drop_column("file_records", "parent_file_id")


def downgrade() -> None:
    op.add_column("file_records", sa.Column("parent_file_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_file_records_parent_file_id", "file_records", "file_records",
        ["parent_file_id"], ["id"], ondelete="SET NULL",
    )
    op.drop_index("ix_file_records_message_id", table_name="file_records")
    op.drop_constraint("fk_file_records_message_id", "file_records", type_="foreignkey")
    op.drop_column("file_records", "message_id")
