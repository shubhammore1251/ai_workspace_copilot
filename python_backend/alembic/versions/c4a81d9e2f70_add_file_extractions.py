"""Add persistent file extraction results."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c4a81d9e2f70"
down_revision: Union[str, Sequence[str], None] = "f3c6e156eaeb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "file_extractions",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True
        ),
        sa.Column(
            "file_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("extraction_type", sa.String(30), nullable=False),
        sa.Column(
            "provider",
            sa.String(50),
            nullable=False,
            server_default="openai",
        ),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="processing",
        ),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["file_id"], ["file_records.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.UniqueConstraint("file_id", name="uq_file_extractions_file_id"),
    )
    op.create_index(
        "ix_file_extractions_user_id",
        "file_extractions",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_file_extractions_user_id", table_name="file_extractions"
    )
    op.drop_table("file_extractions")
