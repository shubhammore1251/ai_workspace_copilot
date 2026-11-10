import os

if not os.environ.get("DATABASE_URL", "").strip():
    os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

from pydantic import TypeAdapter, ValidationError
import pytest
from fastapi import HTTPException

from app.api.connectors import CONNECTORS, get_auth_config_id
from app.core.config import settings
from app.schemas.connectors import Provider
from app.tools.registry import (
    PROVIDERS,
    PROVIDER_REGISTRY,
    classify_tool_name,
    provider_for_tool_name,
    catalog_action,
)

EXPECTED = {
    "gmail": ("Gmail", "composio_gmail_auth_config_id"),
    "slack": ("Slack", "composio_slack_auth_config_id"),
    "hubspot": ("HubSpot", "composio_hubspot_auth_config_id"),
    "trello": ("Trello", "composio_trello_auth_config_id"),
    "zendesk": ("Zendesk", "composio_zendesk_auth_config_id"),
}


def test_selected_integrations_are_registered():
    assert set(CONNECTORS) == set(EXPECTED)
    assert set(PROVIDERS) == set(EXPECTED)
    adapter = TypeAdapter(Provider)
    for provider, (name, setting) in EXPECTED.items():
        assert CONNECTORS[provider]["name"] == name
        assert CONNECTORS[provider]["setting"] == setting
        assert hasattr(settings, setting)
        assert adapter.validate_python(provider) == provider
    with pytest.raises(ValidationError):
        adapter.validate_python("googledrive")


def test_only_implemented_integrations_are_connectable(monkeypatch):
    monkeypatch.setattr(settings, "composio_hubspot_auth_config_id", "hubspot-config")
    assert get_auth_config_id("hubspot") == "hubspot-config"
    monkeypatch.setattr(settings, "composio_trello_auth_config_id", "trello-config")
    monkeypatch.setattr(settings, "composio_zendesk_auth_config_id", "zendesk-config")
    for provider in ("trello", "zendesk"):
        with pytest.raises(HTTPException) as error:
            get_auth_config_id(provider)
        assert error.value.status_code == 404


def test_gmail_and_slack_action_policy_remains_reviewed_only():
    assert catalog_action("GMAIL_FETCH_EMAILS", "gmail")
    assert catalog_action("SLACK_CHAT_POST_MESSAGE", "slack")
    assert catalog_action("HUBSPOT_SEARCH_TICKETS", "hubspot")
    assert catalog_action("HUBSPOT_CREATE_TICKET", "hubspot")
    assert classify_tool_name("HUBSPOT_SEARCH_TICKETS", "hubspot") == "read"
    assert classify_tool_name("HUBSPOT_UPDATE_TICKET", "hubspot") == "write"
    assert catalog_action("TRELLO_CREATE_CARD", "trello") is None
    assert catalog_action("ZENDESK_CREATE_TICKET", "zendesk") is None
    assert catalog_action("SLACK_DELETE_CHANNEL", "slack") is None


def test_unselected_providers_and_provider_mismatch_fail_closed():
    assert provider_for_tool_name("GOOGLEDRIVE_LIST_FILES") is None
    assert classify_tool_name("SLACK_SEND_MESSAGE", "gmail") is None
    assert classify_tool_name("GMAIL_DELETE_MESSAGE", "gmail") is None


def test_registry_marks_trello_and_zendesk_unimplemented():
    assert PROVIDER_REGISTRY["gmail"]["implemented"] is True
    assert PROVIDER_REGISTRY["slack"]["implemented"] is True
    assert PROVIDER_REGISTRY["hubspot"]["implemented"] is True
    assert PROVIDER_REGISTRY["trello"]["implemented"] is False
    assert PROVIDER_REGISTRY["zendesk"]["implemented"] is False
