"""Add centralized integration and action catalogs.

Revision ID: d2a7c9e41b60
Revises: c7e4a91b2d60
"""
from alembic import op
import sqlalchemy as sa

revision = "d2a7c9e41b60"
down_revision = "c7e4a91b2d60"
branch_labels = None
depends_on = None

INTEGRATIONS = [
    ("gmail", "Gmail", "email", "logos:google-gmail", "gmail", "active", True, True),
    ("slack", "Slack", "communication", "devicon:slack", "slack", "active", True, True),
    ("trello", "Trello", "project_management", "devicon:trello", "trello", "unavailable", False, False),
    ("zendesk", "Zendesk", "support", "thesvg-color:zendesk", "zendesk", "unavailable", False, False),
]
ACTIONS = [
    ("GMAIL_FETCH_EMAILS", "gmail", "Fetch emails", "Read recent emails from the connected inbox.", "read", False),
    ("GMAIL_SEARCH_EMAILS", "gmail", "Search emails", "Find emails using search criteria.", "read", False),
    ("GMAIL_GET_EMAIL", "gmail", "Read email", "Read the contents of a selected email.", "read", False),
    ("GMAIL_SEND_EMAIL", "gmail", "Send email", "Send an email after approval.", "write", True),
    ("GMAIL_CREATE_DRAFT", "gmail", "Create draft", "Create an email draft after approval.", "write", True),
    ("GMAIL_SEND_DRAFT", "gmail", "Send draft", "Send an existing draft after approval.", "write", True),
    ("SLACK_LIST_CONVERSATIONS", "slack", "List channels", "List channels in the connected Slack workspace.", "read", False),
    ("SLACK_FETCH_CONVERSATION_HISTORY", "slack", "Read channel messages", "Read recent messages from a channel.", "read", False),
    ("SLACK_SEARCH_MESSAGES", "slack", "Search messages", "Search messages in the connected workspace.", "read", False),
    ("SLACK_CHAT_POST_MESSAGE", "slack", "Post message", "Post a message after approval.", "write", True),
    ("SLACK_REPLY_TO_MESSAGE", "slack", "Reply to message", "Reply in a message thread after approval.", "write", True),
    ("SLACK_ADD_REACTION", "slack", "Add reaction", "Add a reaction after approval.", "write", True),
]


def upgrade() -> None:
    op.create_table(
        "integration_catalog",
        sa.Column("provider", sa.String(50), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("logo_url", sa.String(255), nullable=False),
        sa.Column("toolkit_slug", sa.String(100), nullable=False),
        sa.Column("auth_config_id", sa.String(150), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_implemented", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "integration_action_catalog",
        sa.Column("action_name", sa.String(160), primary_key=True),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("access", sa.String(20), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_integration_action_catalog_provider", "integration_action_catalog", ["provider"])
    integrations = sa.table("integration_catalog", sa.column("provider", sa.String), sa.column("name", sa.String), sa.column("category", sa.String), sa.column("logo_url", sa.String), sa.column("toolkit_slug", sa.String), sa.column("status", sa.String), sa.column("is_enabled", sa.Boolean), sa.column("is_implemented", sa.Boolean))
    actions = sa.table("integration_action_catalog", sa.column("action_name", sa.String), sa.column("provider", sa.String), sa.column("label", sa.String), sa.column("description", sa.Text), sa.column("access", sa.String), sa.column("is_enabled", sa.Boolean), sa.column("requires_approval", sa.Boolean))
    op.bulk_insert(integrations, [dict(provider=p, name=n, category=c, logo_url=l, toolkit_slug=t, status=s, is_enabled=e, is_implemented=i) for p,n,c,l,t,s,e,i in INTEGRATIONS])
    op.bulk_insert(actions, [dict(action_name=a, provider=p, label=l, description=d, access=x, is_enabled=True, requires_approval=r) for a,p,l,d,x,r in ACTIONS])


def downgrade() -> None:
    op.drop_index("ix_integration_action_catalog_provider", table_name="integration_action_catalog")
    op.drop_table("integration_action_catalog")
    op.drop_table("integration_catalog")
