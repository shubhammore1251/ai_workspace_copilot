"""Add staged administrator MFA secret."""
from alembic import op
import sqlalchemy as sa

revision = "f1a8c3d9e620"
down_revision = "b72d9f4a1c63"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("users", sa.Column("admin_mfa_pending_secret", sa.String(length=512), nullable=True))

def downgrade() -> None:
    op.drop_column("users", "admin_mfa_pending_secret")
