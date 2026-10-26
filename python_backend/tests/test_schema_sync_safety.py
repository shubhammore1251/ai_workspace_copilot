import pytest

from app.db.schema_sync import reset_schema


def test_reset_schema_requires_explicit_confirmation():
    with pytest.raises(RuntimeError, match="Schema reset is destructive"):
        reset_schema()


def test_reset_schema_rejects_non_development_environment(monkeypatch):
    from app.db import schema_sync

    monkeypatch.setattr(schema_sync.settings, "environment", "production")
    with pytest.raises(RuntimeError, match="only when ENVIRONMENT"):
        reset_schema(confirm=True)
