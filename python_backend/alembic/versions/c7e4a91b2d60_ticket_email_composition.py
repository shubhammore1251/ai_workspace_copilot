"""Persist structured email composition for ticket chat actions."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c7e4a91b2d60"
down_revision = "f4a8c2d91e70"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("ticket_chat_executions", sa.Column("email_composition", postgresql.JSONB(), nullable=True))

def downgrade() -> None:
    op.drop_column("ticket_chat_executions", "email_composition")
