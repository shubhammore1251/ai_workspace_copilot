import os

if not os.environ.get("DATABASE_URL", "").strip():
    os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

import sys
import types
import uuid
from types import SimpleNamespace
from datetime import datetime, timezone

from app.core.config import settings
from app.services import composio_tool_service as service


class FakeConnection:
    def __init__(
        self,
        *,
        provider="gmail",
        purpose="general",
        account_id="gmail-account-1",
    ):
        self.id = uuid.uuid4()
        self.user_id = uuid.uuid4()
        self.provider = provider
        self.purpose = purpose
        self.status = "connected"
        self.connected_account_id = account_id
        self.composio_user_id = "app-user-1"
        self.created_at = datetime.now(timezone.utc)


class FakeScalars:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeDB:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self, statement):
        entity = statement.column_descriptions[0].get("entity")
        if getattr(entity, "__tablename__", None) == "integration_catalog":
            return FakeScalars(
                [
                    SimpleNamespace(
                        provider="gmail",
                        status="active",
                        is_enabled=True,
                        is_implemented=True,
                    )
                ]
            )
        if getattr(entity, "__tablename__", None) == "integration_action_catalog":
            from app.tools.registry import ACTION_CATALOG

            return FakeScalars(
                [
                    SimpleNamespace(
                        action_name=name,
                        provider=ACTION_CATALOG[name]["provider"],
                        is_enabled=True,
                    )
                    for name in ACTION_CATALOG
                ]
            )
        return FakeScalars(self.rows)


class FakeDiscoveredTool:
    name = "GMAIL_FETCH_EMAILS"
    description = "Fetch emails from Gmail"
    args_schema = {
        "type": "object",
        "properties": {"query": {"type": "string"}},
    }
    version = "20260101_00"


class FakeStructuredTool:
    @classmethod
    def from_function(cls, *, func, name, description, args_schema, metadata=None):
        instance = cls()
        instance.name = name
        instance.description = description
        instance.args_schema = args_schema
        instance.metadata = metadata or {}
        instance._func = func
        return instance

    def invoke(self, arguments):
        return self._func(**arguments)


class FakeToolsAPI:
    def __init__(self, discovered_tools=None):
        self.discovery_calls = []
        self.execution_calls = []
        self.discovered_tools = discovered_tools or [FakeDiscoveredTool()]

    def get(self, user_id, *, tools):
        self.discovery_calls.append({"user_id": user_id, "tools": tools})
        requested = set(tools)
        return [tool for tool in self.discovered_tools if tool.name in requested]

    def execute(self, tool_name, **kwargs):
        self.execution_calls.append(
            {
                "tool_name": tool_name,
                **kwargs,
            }
        )
        return {"data": {"emails": []}, "successful": True}


class FakeComposioClient:
    def __init__(self):
        self.tools = FakeToolsAPI()


def install_fake_langchain(monkeypatch):
    """Stub StructuredTool so tests don't require LangChain or network access."""
    langchain_core = types.ModuleType("langchain_core")
    langchain_tools = types.ModuleType("langchain_core.tools")

    langchain_tools.StructuredTool = FakeStructuredTool
    langchain_core.tools = langchain_tools

    monkeypatch.setitem(sys.modules, "langchain_core", langchain_core)
    monkeypatch.setitem(
        sys.modules,
        "langchain_core.tools",
        langchain_tools,
    )


def test_discovery_uses_supported_get_signature_and_pins_execution_account(
    monkeypatch,
):
    user_id = uuid.uuid4()
    connection = FakeConnection()
    db = FakeDB([connection])
    client = FakeComposioClient()

    monkeypatch.setattr(settings, "composio_api_key", "test-api-key")
    monkeypatch.setattr(
        service,
        "get_composio_client",
        lambda: client,
    )
    install_fake_langchain(monkeypatch)

    tools = service.discover_composio_tools(
        db,
        user_id,
        providers=["gmail"],
    )

    assert len(tools) == 1
    assert tools[0].name == "GMAIL_FETCH_EMAILS"
    assert tools[0].metadata["connector_connection_id"] == str(connection.id)
    assert tools[0].metadata["provider"] == "gmail"
    assert tools[0].metadata["connected_account_id"] == "gmail-account-1"

    # Discovery requests the complete catalog-approved action set in one
    # bulk call, then retries any actions omitted by Composio individually.
    # Every call must use the SDK's supported `tools=[...]` signature.
    assert client.tools.discovery_calls
    discovery_call = client.tools.discovery_calls[0]
    assert discovery_call["user_id"] == "app-user-1"
    assert "GMAIL_FETCH_EMAILS" in discovery_call["tools"]
    assert all(
        call["user_id"] == "app-user-1"
        and isinstance(call["tools"], list)
        and call["tools"]
        for call in client.tools.discovery_calls
    )

    result = tools[0].invoke({"query": "newer_than:7d"})

    assert result["successful"] is True

    assert client.tools.execution_calls == [
        {
            "tool_name": "GMAIL_FETCH_EMAILS",
            "arguments": {"query": "newer_than:7d"},
            "user_id": "app-user-1",
            "connected_account_id": "gmail-account-1",
            "dangerously_skip_version_check": True,
        }
    ]


def test_discovery_does_not_expose_duplicate_tool_names_for_multiple_accounts(
    monkeypatch,
):
    user_id = uuid.uuid4()

    first = FakeConnection(account_id="gmail-account-1")
    second = FakeConnection(account_id="gmail-account-2")

    db = FakeDB([first, second])
    client = FakeComposioClient()

    monkeypatch.setattr(settings, "composio_api_key", "test-api-key")
    monkeypatch.setattr(
        service,
        "get_composio_client",
        lambda: client,
    )
    install_fake_langchain(monkeypatch)

    tools = service.discover_composio_tools(
        db,
        user_id,
        providers=["gmail"],
    )

    assert tools == []


def test_discovered_write_tool_cannot_execute_without_approval(monkeypatch):
    class FakeSendEmailTool(FakeDiscoveredTool):
        name = "GMAIL_SEND_EMAIL"
        description = "Send an email"

    user_id = uuid.uuid4()
    connection = FakeConnection()
    db = FakeDB([connection])
    client = FakeComposioClient()
    client.tools.discovered_tools = [FakeSendEmailTool()]

    monkeypatch.setattr(settings, "composio_api_key", "test-api-key")
    monkeypatch.setattr(service, "get_composio_client", lambda: client)
    install_fake_langchain(monkeypatch)

    tools = service.discover_composio_tools(
        db,
        user_id,
        providers=["gmail"],
        include_writes=True,
    )

    assert len(tools) == 1
    assert tools[0].name == "GMAIL_SEND_EMAIL"

    import pytest

    with pytest.raises(PermissionError, match="persisted approval workflow"):
        tools[0].invoke({"to": "person@example.com", "subject": "Hello"})

    assert client.tools.execution_calls == []


def test_write_discovery_fetches_toolkit_once_and_exposes_read_and_write(monkeypatch):
    class FakeSendEmailTool(FakeDiscoveredTool):
        name = "GMAIL_SEND_EMAIL"
        description = "Send an email"
        args_schema = {"type": "object", "properties": {"to": {"type": "string"}}}

    user_id = uuid.uuid4()
    connection = FakeConnection()
    db = FakeDB([connection])
    client = FakeComposioClient()
    client.tools.discovered_tools = [FakeDiscoveredTool(), FakeSendEmailTool()]

    monkeypatch.setattr(settings, "composio_api_key", "test-api-key")
    monkeypatch.setattr(service, "get_composio_client", lambda: client)
    install_fake_langchain(monkeypatch)

    tools = service.discover_composio_tools(
        db, user_id, providers=["gmail"], include_writes=True
    )

    assert {tool.name for tool in tools} == {"GMAIL_FETCH_EMAILS", "GMAIL_SEND_EMAIL"}

    # The service performs one bulk catalog lookup and may make an individual
    # retry for a catalog action omitted from the bulk response.
    assert client.tools.discovery_calls
    bulk_request = client.tools.discovery_calls[0]
    assert bulk_request["user_id"] == "app-user-1"
    assert {"GMAIL_FETCH_EMAILS", "GMAIL_SEND_EMAIL"}.issubset(
        set(bulk_request["tools"])
    )
    assert all(
        call["user_id"] == "app-user-1"
        and isinstance(call["tools"], list)
        and call["tools"]
        for call in client.tools.discovery_calls
    )


def test_explicit_connection_selection_bypasses_gmail_support_inbound_preference(
    monkeypatch,
):
    user_id = uuid.uuid4()
    support_inbox = FakeConnection(
        purpose="support_inbound", account_id="support-account"
    )
    general_account = FakeConnection(purpose="general", account_id="general-account")
    db = FakeDB([support_inbox, general_account])
    client = FakeComposioClient()

    monkeypatch.setattr(settings, "composio_api_key", "test-api-key")
    monkeypatch.setattr(service, "get_composio_client", lambda: client)
    install_fake_langchain(monkeypatch)

    tools = service.discover_composio_tools(
        db,
        user_id,
        providers=["gmail"],
        connection_id=general_account.id,
    )

    assert len(tools) == 1
    assert tools[0].metadata["connector_connection_id"] == str(general_account.id)
    assert tools[0].metadata["connected_account_id"] == "general-account"


def test_explicit_support_inbound_connection_remains_read_only(monkeypatch):
    user_id = uuid.uuid4()
    support_inbox = FakeConnection(
        purpose="support_inbound", account_id="support-account"
    )
    db = FakeDB([support_inbox])
    client = FakeComposioClient()

    monkeypatch.setattr(settings, "composio_api_key", "test-api-key")
    monkeypatch.setattr(service, "get_composio_client", lambda: client)
    install_fake_langchain(monkeypatch)

    tools = service.discover_composio_tools(
        db,
        user_id,
        providers=["gmail"],
        include_writes=True,
        connection_id=support_inbox.id,
    )

    assert [tool.name for tool in tools] == ["GMAIL_FETCH_EMAILS"]


def test_explicit_connection_wrapper_executes_only_its_persisted_account(monkeypatch):
    authenticated_user_id = uuid.uuid4()
    selected = FakeConnection(account_id="bd-cooper-account")
    selected.user_id = authenticated_user_id
    other = FakeConnection(account_id="shubham-account")
    other.user_id = authenticated_user_id
    db = FakeDB([selected, other])
    client = FakeComposioClient()

    monkeypatch.setattr(settings, "composio_api_key", "test-api-key")
    monkeypatch.setattr(service, "get_composio_client", lambda: client)
    install_fake_langchain(monkeypatch)

    tools = service.discover_composio_tools(
        db,
        authenticated_user_id,
        providers=["gmail"],
        connection_id=selected.id,
    )

    assert len(tools) == 1
    tools[0].invoke({"query": "in:inbox"})
    assert len(client.tools.execution_calls) == 1
    assert (
        client.tools.execution_calls[0]["connected_account_id"] == "bd-cooper-account"
    )
