"""Add configurable usage limits, per-user access grants, and UTC usage events."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0d7a2c9e5f31"
down_revision = "f1a8c3d9e620"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "usage_limit_configs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "limits",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_table(
        "user_access_grants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "unlimited_access", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "limit_overrides",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column(
            "granted_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_table(
        "usage_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric", sa.String(length=80), nullable=False),
        sa.Column("scope_id", sa.String(length=100), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_usage_events_user_metric_created",
        "usage_events",
        ["user_id", "metric", "created_at"],
    )
    op.create_index(
        "ix_usage_events_user_metric_scope_created",
        "usage_events",
        ["user_id", "metric", "scope_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_usage_events_user_metric_scope_created", table_name="usage_events"
    )
    op.drop_index("ix_usage_events_user_metric_created", table_name="usage_events")
    op.drop_table("usage_events")
    op.drop_table("user_access_grants")
    op.drop_table("usage_limit_configs")
