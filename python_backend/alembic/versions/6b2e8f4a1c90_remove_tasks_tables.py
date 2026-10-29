"""Remove retired task workflow tables.

Revision ID: 6b2e8f4a1c90
Revises: 5a7c9d2e4f11
Create Date: 2026-10-29

The original task migration remains in history for existing installations, but
this migration removes its tables from upgraded databases.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "6b2e8f4a1c90"
down_revision: Union[str, Sequence[str], None] = "5a7c9d2e4f11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "task_events" in tables:
        op.drop_table("task_events")
    if "tasks" in tables:
        op.drop_table("tasks")


def downgrade() -> None:
    raise NotImplementedError(
        "The retired task workflow is not restored by downgrade. Restore from a database backup if required."
    )
