import os
if not os.environ.get("DATABASE_URL", "").strip():
    os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.integration_catalog import IntegrationCatalog, IntegrationActionCatalog


def test_database_catalog_tracks_availability_and_reviewed_actions():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine, tables=[IntegrationCatalog.__table__, IntegrationActionCatalog.__table__])
    with Session(engine) as db:
        db.add_all([
            IntegrationCatalog(provider="gmail", name="Gmail", category="email", logo_url="gmail", toolkit_slug="gmail", status="active", is_enabled=True, is_implemented=True),
            IntegrationCatalog(provider="trello", name="Trello", category="project_management", logo_url="trello", toolkit_slug="trello", status="unavailable", is_enabled=False, is_implemented=False),
            IntegrationActionCatalog(action_name="GMAIL_FETCH_EMAILS", provider="gmail", label="Fetch emails", description="Read inbox", access="read", is_enabled=True, requires_approval=False),
        ])
        db.commit()
        rows = db.scalars(select(IntegrationCatalog)).all()
        available = {row.provider for row in rows if row.status == "active" and row.is_enabled and row.is_implemented}
        assert available == {"gmail"}
        assert db.get(IntegrationActionCatalog, "GMAIL_FETCH_EMAILS").is_enabled is True
        assert db.get(IntegrationActionCatalog, "TRELLO_CREATE_CARD") is None
