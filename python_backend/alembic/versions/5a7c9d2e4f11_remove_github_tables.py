"""Remove retired GitHub integration tables.

Keep the original GitHub migration in history so existing databases can replay
the migration chain; this revision removes its tables safely from upgraded DBs.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "5a7c9d2e4f11"
down_revision: Union[str, Sequence[str], None] = "4d8f2a6c9b10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    # Drop child table first so foreign-key dependencies are respected.
    for table_name in ("github_repositories", "github_connections", "github_oauth_states"):
        if table_name in tables:
            op.drop_table(table_name)


def downgrade() -> None:
    raise NotImplementedError(
        "GitHub integration tables were retired. Restore from a database backup "
        "if you need to roll back this migration."
    )
