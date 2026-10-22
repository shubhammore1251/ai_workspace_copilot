"""Add file provenance and generated artifact metadata."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "2a9d4f7c1e60"
down_revision: Union[str, Sequence[str], None] = "0a19b39b68d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("file_records", sa.Column("file_role", sa.String(length=32), nullable=False, server_default="upload"))
    op.add_column("file_records", sa.Column("created_by_type", sa.String(length=24), nullable=False, server_default="user"))
    op.add_column("file_records", sa.Column("artifact_type", sa.String(length=40), nullable=False, server_default="source_data"))
    op.add_column("file_records", sa.Column("parent_file_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("file_records", sa.Column("metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'")))
    op.create_foreign_key("fk_file_records_parent_file_id", "file_records", "file_records", ["parent_file_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_file_records_role_type", "file_records", ["file_role", "artifact_type"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_file_records_role_type", table_name="file_records")
    op.drop_constraint("fk_file_records_parent_file_id", "file_records", type_="foreignkey")
    op.drop_column("file_records", "metadata")
    op.drop_column("file_records", "parent_file_id")
    op.drop_column("file_records", "artifact_type")
    op.drop_column("file_records", "created_by_type")
    op.drop_column("file_records", "file_role")
