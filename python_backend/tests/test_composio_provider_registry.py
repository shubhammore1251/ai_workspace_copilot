import os

# Importing the FastAPI router initializes the SQLAlchemy engine. The router
# registry test does not connect to a database, so provide a valid local URL
# when a developer/test environment has not supplied one.
if not os.environ.get("DATABASE_URL", "").strip():
    os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

from pydantic import TypeAdapter, ValidationError
import pytest

from app.api.connectors import CONNECTORS
from app.core.config import settings
from app.schemas.connectors import Provider
from app.tools.registry import PROVIDERS, classify_tool_name, provider_for_tool_name


EXPECTED_CONNECTORS = {
    "gmail": ("Gmail", "gmail", "composio_gmail_auth_config_id"),
    "googlesheets": ("Google Sheets", "googlesheets", "composio_google_sheets_auth_config_id"),
    "googledrive": ("Google Drive", "googledrive", "composio_google_drive_auth_config_id"),
    "trello": ("Trello", "trello", "composio_trello_auth_config_id"),
    "microsoft_teams": ("Microsoft Teams", "microsoft_teams", "composio_microsoft_teams_auth_config_id"),
    "jira": ("Jira", "jira", "composio_jira_auth_config_id"),
    "googlecalendar": ("Google Calendar", "googlecalendar", "composio_google_calendar_auth_config_id"),
    "slack": ("Slack", "slack", "composio_slack_auth_config_id"),
    "outlook": ("Outlook", "outlook", "composio_outlook_auth_config_id"),
    "notion": ("Notion", "notion", "composio_notion_auth_config_id"),
    "hubspot": ("HubSpot", "hubspot", "composio_hubspot_auth_config_id"),
    "zendesk": ("Zendesk", "zendesk", "composio_zendesk_auth_config_id"),
}


def test_all_twelve_connectors_are_registered_with_matching_settings():
    assert set(CONNECTORS) == set(EXPECTED_CONNECTORS)
    assert set(PROVIDERS) == set(EXPECTED_CONNECTORS)
    provider_adapter = TypeAdapter(Provider)

    for provider, (name, toolkit_slug, setting_name) in EXPECTED_CONNECTORS.items():
        connector = CONNECTORS[provider]
        assert connector["name"] == name
        assert connector["toolkit_slug"] == toolkit_slug
        assert connector["setting"] == setting_name
        assert hasattr(settings, setting_name)
        assert provider_adapter.validate_python(provider) == provider


def test_provider_schema_rejects_unsupported_integrations():
    provider_adapter = TypeAdapter(Provider)
    with pytest.raises(ValidationError):
        provider_adapter.validate_python("github")


@pytest.mark.parametrize(
    ("tool_name", "provider", "expected_access"),
    [
        ("GMAIL_FETCH_EMAILS", "gmail", "read"),
        ("GOOGLESHEETS_GET_SPREADSHEET", "googlesheets", "read"),
        ("GOOGLESHEETS_BATCH_GET_VALUES", "googlesheets", "read"),
        ("GOOGLEDRIVE_LIST_FILES", "googledrive", "read"),
        ("TRELLO_GET_BOARD", "trello", "read"),
        ("MICROSOFT_TEAMS_LIST_MESSAGES", "microsoft_teams", "read"),
        ("JIRA_SEARCH_ISSUES", "jira", "read"),
        ("GOOGLECALENDAR_LIST_EVENTS", "googlecalendar", "read"),
        ("SLACK_SEARCH_MESSAGES", "slack", "read"),
        ("OUTLOOK_SEARCH_MESSAGES", "outlook", "read"),
        ("NOTION_SEARCH_PAGES", "notion", "read"),
        ("HUBSPOT_SEARCH_CRM_OBJECTS", "hubspot", "read"),
        ("ZENDESK_LIST_TICKETS", "zendesk", "read"),
        ("GOOGLESHEETS_BATCH_UPDATE_VALUES", "googlesheets", "write"),
        ("TRELLO_CREATE_CARD", "trello", "write"),
        ("MICROSOFT_TEAMS_SEND_MESSAGE", "microsoft_teams", "write"),
        ("JIRA_CREATE_ISSUE", "jira", "write"),
        ("GOOGLECALENDAR_CREATE_EVENT", "googlecalendar", "write"),
        ("SLACK_SEND_MESSAGE", "slack", "write"),
        ("OUTLOOK_SEND_EMAIL", "outlook", "write"),
        ("NOTION_CREATE_PAGE", "notion", "write"),
        ("HUBSPOT_CREATE_CONTACT", "hubspot", "write"),
        ("ZENDESK_CREATE_TICKET", "zendesk", "write"),
    ],
)
def test_provider_actions_are_classified_for_all_integrations(tool_name, provider, expected_access):
    assert provider_for_tool_name(tool_name) == provider
    assert classify_tool_name(tool_name, provider) == expected_access


@pytest.mark.parametrize(
    "tool_name",
    [
        "GOOGLEDRIVE_DELETE_FILE",
        "GOOGLEDRIVE_GET_AND_DELETE_FILE",
        "GOOGLEDRIVE_SHARE_FILE",
        "SLACK_DELETE_MESSAGE",
        "OUTLOOK_PERMANENT_DELETE_MESSAGE",
        "NOTION_REMOVE_USER",
        "HUBSPOT_GRANT_ACCESS",
        "JIRA_SHARE_ISSUE",
        "GITHUB_LIST_REPOSITORIES",
        "UNKNOWN_TOOL",
    ],
)
def test_destructive_access_control_and_unregistered_actions_fail_closed(tool_name):
    assert classify_tool_name(tool_name) is None


def test_provider_mismatch_fails_closed():
    assert classify_tool_name("SLACK_SEND_MESSAGE", "gmail") is None
    assert classify_tool_name("MICROSOFT_TEAMS_LIST_MESSAGES", "slack") is None


def test_approved_write_execution_accepts_new_provider_and_still_revalidates(monkeypatch):
    import uuid

    from app.models import Task
    from app.services import composio_tool_service, task_service

    user_id = uuid.uuid4()
    task_id = uuid.uuid4()
    task = Task(
        id=task_id,
        user_id=user_id,
        title="Approved Teams message",
        input_text="Send the approved Teams update",
        status="queued",
        progress=50,
        result={
            "approval_required": True,
            "action_plan": {
                "tool_name": "MICROSOFT_TEAMS_SEND_MESSAGE",
                "provider": "microsoft_teams",
                "connected_account_id": "teams-account-1",
                "arguments": {"message": "Approved update"},
                "requires_approval": True,
            },
        },
    )

    class FakeDB:
        def __init__(self):
            self.events = []

        def scalar(self, statement):
            return task

        def add(self, item):
            self.events.append(item)

        def commit(self):
            pass

        def refresh(self, item):
            pass

        def rollback(self):
            pass

    calls = []
    monkeypatch.setattr(
        composio_tool_service,
        "invoke_composio_tool",
        lambda **kwargs: calls.append(kwargs) or {"message_id": "teams-message-1"},
    )

    result = task_service.execute_approved_action(FakeDB(), user_id, task_id)

    assert result.status == "completed"
    assert result.result["execution_status"] == "completed"
    assert len(calls) == 1
    assert calls[0]["tool_name"] == "MICROSOFT_TEAMS_SEND_MESSAGE"
    assert calls[0]["connected_account_id"] == "teams-account-1"


def test_connector_catalog_exposes_all_providers_and_configuration_status(monkeypatch):
    from app.api.connectors import list_connectors

    for _, _, setting_name in EXPECTED_CONNECTORS.values():
        monkeypatch.setattr(settings, setting_name, "")
    monkeypatch.setattr(settings, "composio_gmail_auth_config_id", "authcfg-test-gmail")

    result = list_connectors()
    assert {item.provider for item in result} == set(EXPECTED_CONNECTORS)
    assert len(result) == 12
    assert next(item for item in result if item.provider == "gmail").configured is True
    assert next(item for item in result if item.provider == "zendesk").configured is False


def test_missing_auth_config_id_returns_service_unavailable(monkeypatch):
    from fastapi import HTTPException
    from app.api.connectors import get_auth_config_id

    monkeypatch.setattr(settings, "composio_zendesk_auth_config_id", "")
    with pytest.raises(HTTPException) as error:
        get_auth_config_id("zendesk")
    assert error.value.status_code == 503
