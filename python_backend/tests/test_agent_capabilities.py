import pytest


def test_action_request_classification_separates_read_and_write():
    from app.tools.registry import classify_action_request

    read = classify_action_request("Search email for the invoice")
    assert read["allowlisted"] is True
    assert read["access"] == "read"
    assert read["requires_approval"] is False

    write = classify_action_request("Send email to the client")
    assert write["allowlisted"] is True
    assert write["access"] == "write"
    assert write["requires_approval"] is True


def test_unrecognized_action_is_not_silently_allowlisted():
    from app.tools.registry import classify_action_request, classify_tool_name

    result = classify_action_request("Delete every file in my account")
    assert result["allowlisted"] is False
    assert result["requires_approval"] is True
    assert classify_tool_name("GOOGLEDRIVE_DELETE_FILE") is None


def test_composio_tool_name_policy_only_allows_known_reads_and_writes():
    from app.tools.registry import classify_tool_name

    assert classify_tool_name("GMAIL_FETCH_EMAILS", "gmail") == "read"
    assert classify_tool_name("GOOGLEDRIVE_LIST_FILES", "googledrive") == "read"
    assert classify_tool_name("GMAIL_SEND_EMAIL", "gmail") == "write"
    assert classify_tool_name("GOOGLEDRIVE_DELETE_FILE", "googledrive") is None
    assert classify_tool_name("SLACK_SEND_MESSAGE", "gmail") is None


def test_support_triage_classifies_billing_and_marks_duplicate_charge_urgent():
    from app.services.ticket_ingestion import classify_ticket

    result = classify_ticket("Subscription payment", "I was charged twice this month.")
    assert result["category"] == "billing"
    assert result["priority"] == "urgent"
    assert result["recommended_action"] == "escalate"
    assert "invoice_or_transaction_reference" in result["missing_information"]


def test_url_reader_rejects_localhost_without_network_access():
    from tools.web_scraper import _validate_public_url

    with pytest.raises(ValueError, match="Private and local network"):
        _validate_public_url("http://localhost/admin")


def test_write_tool_call_is_persisted_for_approval_without_execution(monkeypatch):
    import uuid
    from types import SimpleNamespace

    from app.agents.tools_agent import agent as action_agent
    from app.models import Task, TaskEvent

    class FakeTool:
        name = "GMAIL_SEND_EMAIL"
        description = "Send email"
        args_schema = None
        invoked = False

        def invoke(self, arguments):
            self.invoked = True
            raise AssertionError("write tool must not run before approval")

    class FakeDB:
        def __init__(self):
            self.added = []
        def add(self, item):
            self.added.append(item)
        def flush(self):
            for item in self.added:
                if isinstance(item, Task) and item.id is None:
                    item.id = uuid.uuid4()
        def commit(self):
            pass
        def refresh(self, item):
            pass
        def get(self, model, record_id):
            return next((item for item in self.added if isinstance(item, model) and item.id == record_id), None)

    fake_tool = FakeTool()
    monkeypatch.setattr(action_agent, "discover_composio_tools", lambda *args, **kwargs: [fake_tool])

    class FakeBoundLLM:
        def invoke(self, messages):
            return SimpleNamespace(tool_calls=[{
                "name": "GMAIL_SEND_EMAIL",
                "args": {"recipient": "client@example.com", "subject": "Update", "body": "Hello"},
                "id": "call_1",
            }])
    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass
        def bind_tools(self, tools, **kwargs):
            assert tools == [fake_tool]
            return FakeBoundLLM()

    monkeypatch.setattr(action_agent, "ChatOpenAI", FakeChatOpenAI)
    monkeypatch.setattr(action_agent, "resolve_unique_connection_id", lambda *args, **kwargs: "account-123")
    db = FakeDB()
    result = action_agent.run_tools_actions_agent(db, uuid.uuid4(), "Send an email to the client")

    task = next(item for item in db.added if isinstance(item, Task))
    assert result["status"] == "needs_approval"
    assert task.status == "waiting_for_approval"
    assert task.result["action_plan"]["tool_name"] == "GMAIL_SEND_EMAIL"
    assert task.result["action_plan"]["connected_account_id"] == "account-123"
    assert fake_tool.invoked is False
    assert any(isinstance(item, TaskEvent) and item.event_type == "approval_requested" for item in db.added)


def test_approved_action_executes_only_after_approval(monkeypatch):
    import uuid
    from app.models import Task
    from app.services import composio_tool_service, task_service

    user_id = uuid.uuid4()
    task_id = uuid.uuid4()
    task = Task(
        id=task_id,
        user_id=user_id,
        title="Approved email",
        input_text="Send the approved email",
        status="queued",
        progress=50,
        result={
            "approval_required": True,
            "action_plan": {
                "tool_name": "GMAIL_SEND_EMAIL",
                "provider": "gmail",
                "connected_account_id": "account-123",
                "arguments": {"recipient": "client@example.com", "subject": "Update", "body": "Approved"},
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
        lambda **kwargs: calls.append(kwargs) or {"message_id": "sent-1"},
    )
    result = task_service.execute_approved_action(FakeDB(), user_id, task_id)

    assert result.status == "completed"
    assert result.result["execution_status"] == "completed"
    assert result.result["action_result"] == {"message_id": "sent-1"}
    assert len(calls) == 1