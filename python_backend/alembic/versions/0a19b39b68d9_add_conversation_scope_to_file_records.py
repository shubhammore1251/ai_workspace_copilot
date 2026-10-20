
"""Add conversation scope to file records."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0a19b39b68d9"
down_revision: Union[str, Sequence[str], None] = "c4a81d9e2f70"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "file_records",
        sa.Column(
            "conversation_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_file_records_conversation_id",
        "file_records",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_index(
        "ix_file_records_conversation_id",
        "file_records",
        ["conversation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_file_records_conversation_id",
        table_name="file_records",
    )

    op.drop_constraint(
        "fk_file_records_conversation_id",
        "file_records",
        type_="foreignkey",
    )

    op.drop_column("file_records", "conversation_id")
