from types import SimpleNamespace
from uuid import uuid4

from app.services import email_ingestion_worker as worker


class FakeTool:
    def __init__(self, name, parameters, result=None):
        self.name = name
        self.input_parameters = {"properties": {key: {} for key in parameters}}
        self.result = result or {"messages": []}
        self.calls = []

    def invoke(self, arguments):
        self.calls.append(arguments)
        return self.result


class FakeTools:
    def __init__(self, tools):
        self.available = tools
        self.kwargs = None

    def get(self, *args, **kwargs):
        self.kwargs = (args, kwargs)
        return self.available


def test_discovers_action_scoped_to_connected_account(monkeypatch):
    irrelevant = FakeTool("GMAIL_SEND_EMAIL", {"to", "subject", "body"})
    read_action = FakeTool(
        "GMAIL_FETCH_EMAILS",
        {"user_id", "query", "max_results", "page_token"},
        {"messages": [{"id": "m1"}], "nextPageToken": "next"},
    )
    fake_tools = FakeTools([irrelevant, read_action])
    fake_client = SimpleNamespace(tools=fake_tools)
    monkeypatch.setattr(worker, "get_composio_client", lambda: fake_client)
    connection = SimpleNamespace(
        user_id=uuid4(),
        composio_user_id="workspace-user",
        connected_account_id="connected-account-123",
        toolkit_slug="gmail",
    )

    selected = worker._find_search_tool(None, connection.user_id, connection)

    assert selected == (
        "GMAIL_FETCH_EMAILS",
        {"user_id", "query", "max_results", "page_token"},
    )
    args, kwargs = fake_tools.kwargs
    assert args == ("workspace-user",)
    assert kwargs["toolkits"] == ["gmail"]


def test_fetch_builds_only_supported_arguments(monkeypatch):
    read_action = FakeTool(
        "GMAIL_FETCH_EMAILS",
        {"user_id", "query", "max_results", "page_token"},
        {"messages": [{"id": "m1"}], "nextPageToken": "next"},
    )

    class FakeExecutionTools(FakeTools):
        def execute(self, **kwargs):
            self.execution = kwargs
            return {"successful": True, "data": read_action.result}

    fake_tools = FakeExecutionTools([read_action])
    monkeypatch.setattr(
        worker, "get_composio_client", lambda: SimpleNamespace(tools=fake_tools)
    )
    monkeypatch.setattr(
        worker,
        "_find_search_tool",
        lambda *_: (
            "GMAIL_FETCH_EMAILS",
            {"user_id", "query", "max_results", "page_token"},
        ),
    )
    connection = SimpleNamespace(
        user_id=uuid4(),
        composio_user_id="workspace-user",
        connected_account_id="account",
        toolkit_slug="gmail",
    )

    messages, next_token = worker._fetch_batch(
        None, connection, 20, page_token="previous"
    )

    assert messages == [{"id": "m1"}]
    assert next_token == "next"
    assert fake_tools.execution["arguments"] == {
        "user_id": "me",
        # Celery ingestion remains limited to unread Primary Inbox mail from
        # the last 30 days; manual Ticket Assistant fetch uses a different query.
        "query": "in:inbox category:primary is:unread newer_than:30d",
        "max_results": 20,
        "page_token": "previous",
    }


def test_discovery_fails_closed_when_no_read_action(monkeypatch):
    fake_tools = FakeTools([FakeTool("GMAIL_SEND_EMAIL", {"to", "body"})])
    monkeypatch.setattr(
        worker,
        "get_composio_client",
        lambda: SimpleNamespace(tools=fake_tools),
    )
    connection = SimpleNamespace(
        user_id=uuid4(),
        composio_user_id="workspace-user",
        connected_account_id="connected-account-123",
        toolkit_slug="gmail",
    )

    try:
        worker._find_search_tool(None, connection.user_id, connection)
    except RuntimeError as exc:
        assert "Required Composio Gmail action" in str(exc)
    else:
        raise AssertionError("Expected action discovery to fail closed")


def test_malformed_message_does_not_block_email_pagination_checkpoint(monkeypatch):
    connection = SimpleNamespace(
        id=uuid4(),
        user_id=uuid4(),
        provider="gmail",
        purpose="support_inbound",
        status="connected",
        connected_account_id="connected-account-123",
        email_page_token=None,
        last_email_sync_at=None,
    )

    class FakeRows:
        def all(self):
            return [connection]

    class FakeDb:
        def __init__(self):
            self.commits = 0
            self.rollbacks = 0

        def scalars(self, statement):
            return FakeRows()

        def get(self, model, identity):
            return None

        def scalar(self, statement):
            return None

        def commit(self):
            self.commits += 1

        def rollback(self):
            self.rollbacks += 1

    db = FakeDb()
    monkeypatch.setattr(
        worker,
        "_fetch_batch",
        lambda *args, **kwargs: ([{"id": "malformed-message"}], "next-page-token"),
    )
    monkeypatch.setattr(
        worker,
        "persist_external_ticket",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("Malformed message should not be persisted")
        ),
    )

    totals = worker.poll_support_mailboxes(
        db,
        batch_size=10,
        max_batches_per_connection=1,
    )

    assert totals["fetched"] == 1
    assert totals["skipped"] == 1
    assert totals["errors"] == 0
    assert connection.email_page_token == "next-page-token"
    assert db.commits >= 1


def test_mark_gmail_message_read_removes_unread_label(monkeypatch):
    modify = FakeTool(
        "GMAIL_MODIFY_MESSAGE",
        {"user_id", "message_id", "remove_label_ids"},
    )

    class FakeExecutionTools(FakeTools):
        def execute(self, **kwargs):
            self.execution = kwargs
            return {"successful": True, "data": {}}

    fake_tools = FakeExecutionTools([modify])
    monkeypatch.setattr(
        worker, "get_composio_client", lambda: SimpleNamespace(tools=fake_tools)
    )
    connection = SimpleNamespace(
        composio_user_id="workspace-user",
        connected_account_id="connected-account",
        toolkit_slug="gmail",
    )

    worker._mark_gmail_message_read(connection, "gmail-message-123")

    assert fake_tools.execution["slug"] == "GMAIL_MODIFY_MESSAGE"
    assert fake_tools.execution["arguments"] == {
        "user_id": "me",
        "message_id": "gmail-message-123",
        "remove_label_ids": ["UNREAD"],
    }
