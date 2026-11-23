"""Add database-backed admin roles and session-scoped MFA verification."""
from alembic import op
import sqlalchemy as sa

revision = "b72d9f4a1c63"
down_revision = "a91c7e4d2b60"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("users", sa.Column("role", sa.String(length=20), nullable=False, server_default="user"))
    op.add_column("users", sa.Column("admin_mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("admin_mfa_secret", sa.String(length=512), nullable=True))
    op.add_column("user_sessions", sa.Column("admin_mfa_verified_at", sa.DateTime(timezone=True), nullable=True))

def downgrade() -> None:
    op.drop_column("user_sessions", "admin_mfa_verified_at")
    op.drop_column("users", "admin_mfa_secret")
    op.drop_column("users", "admin_mfa_enabled")
    op.drop_column("users", "role")
