from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.integration_catalog import IntegrationActionCatalog, IntegrationCatalog
from scripts.seed_integration_catalog import seed_integration_catalog
from app.tools.registry import ACTION_CATALOG


def _session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[IntegrationCatalog.__table__, IntegrationActionCatalog.__table__],
    )
    return Session(engine)


def test_seed_integration_catalog_inserts_all_selected_providers_and_actions():
    with _session() as db:
        result = seed_integration_catalog(db)

        assert result.integrations_inserted == 5
        assert result.actions_inserted == len(ACTION_CATALOG)
        assert db.scalar(select(func.count()).select_from(IntegrationCatalog)) == 5
        assert db.scalar(
            select(func.count()).select_from(IntegrationActionCatalog)
        ) == len(ACTION_CATALOG)

        gmail = db.get(IntegrationCatalog, "gmail")
        slack = db.get(IntegrationCatalog, "slack")
        hubspot = db.get(IntegrationCatalog, "hubspot")
        trello = db.get(IntegrationCatalog, "trello")
        zendesk = db.get(IntegrationCatalog, "zendesk")

        assert gmail is not None and gmail.is_enabled and gmail.is_implemented
        assert slack is not None and slack.is_enabled and slack.is_implemented
        assert hubspot is not None and hubspot.is_enabled and hubspot.is_implemented
        assert (
            trello is not None and not trello.is_enabled and not trello.is_implemented
        )
        assert trello.status == "unavailable"
        assert (
            zendesk is not None
            and not zendesk.is_enabled
            and not zendesk.is_implemented
        )
        assert zendesk.status == "unavailable"

        gmail_read = db.get(IntegrationActionCatalog, "GMAIL_FETCH_EMAILS")
        gmail_write = db.get(IntegrationActionCatalog, "GMAIL_SEND_EMAIL")
        slack_write = db.get(IntegrationActionCatalog, "SLACK_CHAT_POST_MESSAGE")
        hubspot_search = db.get(IntegrationActionCatalog, "HUBSPOT_SEARCH_TICKETS")
        hubspot_update = db.get(IntegrationActionCatalog, "HUBSPOT_UPDATE_TICKET")
        assert hubspot_search is not None and hubspot_search.access == "read"
        assert hubspot_search.is_enabled and not hubspot_search.requires_approval
        assert hubspot_update is not None and hubspot_update.access == "write"
        assert hubspot_update.is_enabled and hubspot_update.requires_approval
        assert gmail_read is not None
        assert gmail_read.access == "read"
        assert gmail_read.is_enabled is True
        assert gmail_read.requires_approval is False
        assert gmail_write is not None
        assert gmail_write.access == "write"
        assert gmail_write.requires_approval is True
        assert slack_write is not None
        assert slack_write.access == "write"
        assert slack_write.requires_approval is True


def test_seed_is_idempotent_and_preserves_database_auth_config_id():
    with _session() as db:
        first = seed_integration_catalog(db)
        gmail = db.get(IntegrationCatalog, "gmail")
        assert gmail is not None
        gmail.auth_config_id = "database-managed-auth-config"
        db.commit()

        second = seed_integration_catalog(db)

        assert first.integrations_inserted == 5
        assert first.actions_inserted == len(ACTION_CATALOG)
        assert second.integrations_inserted == 0
        assert second.actions_inserted == 0
        assert second.integrations_updated == 5
        assert second.actions_updated == len(ACTION_CATALOG)
        assert (
            db.get(IntegrationCatalog, "gmail").auth_config_id
            == "database-managed-auth-config"
        )
        assert db.scalar(select(func.count()).select_from(IntegrationCatalog)) == 5
        assert db.scalar(
            select(func.count()).select_from(IntegrationActionCatalog)
        ) == len(ACTION_CATALOG)


def test_seed_disables_obsolete_composio_slugs():
    with _session() as db:
        db.add(
            IntegrationActionCatalog(
                action_name="GMAIL_SEARCH_EMAILS",
                provider="gmail",
                label="Search emails",
                description="Obsolete slug",
                access="read",
                is_enabled=True,
                requires_approval=False,
            )
        )
        db.add(
            IntegrationActionCatalog(
                action_name="SLACK_REPLY_TO_MESSAGE",
                provider="slack",
                label="Reply to message",
                description="Obsolete slug",
                access="write",
                is_enabled=True,
                requires_approval=True,
            )
        )
        db.commit()

        seed_integration_catalog(db)

        assert (
            db.get(IntegrationActionCatalog, "GMAIL_SEARCH_EMAILS").is_enabled is False
        )
        assert (
            db.get(IntegrationActionCatalog, "SLACK_REPLY_TO_MESSAGE").is_enabled
            is False
        )
        enabled = {
            row.action_name
            for row in db.scalars(select(IntegrationActionCatalog)).all()
            if row.is_enabled
        }
        assert enabled == set(ACTION_CATALOG)


def test_seed_contains_only_reviewed_actions():
    from app.tools.registry import ACTION_CATALOG

    expected = set(ACTION_CATALOG)
    with _session() as db:
        seed_integration_catalog(db)
        rows = db.scalars(select(IntegrationActionCatalog)).all()
        assert {row.action_name for row in rows if row.is_enabled} == expected
