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
    # Google Drive is outside the currently supported provider registry.
    assert classify_tool_name("GOOGLEDRIVE_LIST_FILES", "googledrive") is None
    assert classify_tool_name("GMAIL_SEND_EMAIL", "gmail") == "write"
    assert classify_tool_name("GOOGLEDRIVE_DELETE_FILE", "googledrive") is None
    assert classify_tool_name("SLACK_SEND_MESSAGE", "gmail") is None


def test_support_triage_classifies_billing_and_marks_duplicate_charge_urgent():
    from app.services.ticket_ingestion import classify_ticket

    result = classify_ticket(
        "Subscription payment",
        "I was charged twice this month.",
    )
    assert result["category"] == "billing"
    assert result["priority"] == "urgent"
    assert result["recommended_action"] == "escalate"
    assert "invoice_or_transaction_reference" in result["missing_information"]


def test_url_reader_rejects_localhost_without_network_access():
    from tools.web_scraper import _validate_public_url

    with pytest.raises(ValueError, match="Private and local network"):
        _validate_public_url("http://localhost/admin")


def test_tools_agent_never_discovers_or_executes_write_tools(monkeypatch):
    import uuid
    from types import SimpleNamespace

    from app.agents.tools_agent import agent as action_agent

    monkeypatch.setattr(
        action_agent, "get_connected_providers", lambda db, user_id: ["gmail"]
    )

    class FakeTool:
        name = "GMAIL_FETCH_EMAILS"
        description = "Fetch email"
        args_schema = None
        invoked = False

        def invoke(self, arguments):
            self.invoked = True
            return {"messages": []}

    read_tool = FakeTool()
    discovery_calls = []

    def fake_discover(db, user_id, *, providers=None, include_writes=False):
        discovery_calls.append((db, user_id, include_writes))
        return [read_tool]

    monkeypatch.setattr(
        action_agent,
        "discover_composio_tools",
        fake_discover,
    )
    monkeypatch.setattr(
        action_agent.settings,
        "openai_api_key",
        "test-key",
    )

    class FakeBoundLLM:
        def invoke(self, messages):
            return SimpleNamespace(
                content="I cannot send emails because write actions are disabled.",
                tool_calls=[],
            )

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools, **kwargs):
            assert tools == [read_tool]
            return FakeBoundLLM()

    monkeypatch.setattr(
        action_agent,
        "create_chat_model",
        FakeChatOpenAI,
    )

    result = action_agent.run_tools_actions_agent(
        object(),
        uuid.uuid4(),
        "Send an email to the client",
    )

    assert result["status"] == "failed"
    assert result["error"] == "integration_write_tool_unavailable"
    assert len(discovery_calls) == 1
    assert read_tool.invoked is False

    assert discovery_calls[0][0] is not None
    assert discovery_calls[0][1] is not None
    assert discovery_calls[0][2] is True


def test_tools_agent_reports_model_initialization_errors(monkeypatch):
    import uuid

    from app.agents.tools_agent import agent as action_agent

    class FakeTool:
        name = "GMAIL_FETCH_EMAILS"

    monkeypatch.setattr(
        action_agent,
        "discover_composio_tools",
        lambda *args, **kwargs: [FakeTool()],
    )
    monkeypatch.setattr(
        action_agent.settings,
        "openai_api_key",
        "test-key",
    )

    class BrokenChatOpenAI:
        def __init__(self, **kwargs):
            raise TypeError("simulated model initialization failure")

    monkeypatch.setattr(
        action_agent,
        "create_chat_model",
        BrokenChatOpenAI,
    )

    result = action_agent.run_tools_actions_agent(
        object(),
        uuid.uuid4(),
        "Search my Gmail",
    )

    assert result["status"] == "failed"
    assert result["error"] == "tools_agent_initialization_failed"
    assert "simulated model initialization failure" in result["data"]["reason"]


def test_gmail_fetch_emails_null_query_defaults_to_primary_inbox():
    from app.agents.tools_agent.agent import _normalize_tool_arguments

    assert _normalize_tool_arguments(
        "GMAIL_FETCH_EMAILS",
        {"query": None, "max_results": 3},
    ) == {
        "query": "in:inbox category:primary",
        "max_results": 3,
    }


def test_tool_argument_normalization_does_not_change_other_tools_or_fields():
    from app.agents.tools_agent.agent import _normalize_tool_arguments

    arguments = {"query": None, "other": None}

    assert (
        _normalize_tool_arguments(
            "SLACK_SEARCH_MESSAGES",
            arguments,
        )
        == arguments
    )

    assert _normalize_tool_arguments(
        "GMAIL_FETCH_EMAILS",
        {"query": "in:inbox"},
    ) == {"query": "in:inbox"}


def test_tools_agent_persists_write_for_approval_without_invoking_tool(monkeypatch):
    import uuid
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace

    from app.agents.tools_agent import agent as action_agent

    monkeypatch.setattr(
        action_agent, "get_connected_providers", lambda db, user_id: ["gmail"]
    )

    class FakeTool:
        name = "GMAIL_SEND_EMAIL"
        description = "Send an email"
        args_schema = {"type": "object", "properties": {}}
        metadata = {
            "connector_connection_id": str(uuid.uuid4()),
            "provider": "gmail",
            "connected_account_id": "gmail-account-1",
        }
        invoked = False

        def invoke(self, arguments):
            self.invoked = True
            raise AssertionError("A write tool must not execute before approval.")

    write_tool = FakeTool()
    monkeypatch.setattr(
        action_agent,
        "discover_composio_tools",
        lambda *args, **kwargs: [write_tool],
    )
    monkeypatch.setattr(action_agent.settings, "openai_api_key", "test-key")

    class FakeBoundLLM:
        def invoke(self, messages):
            return SimpleNamespace(
                content="",
                tool_calls=[
                    {
                        "name": "GMAIL_SEND_EMAIL",
                        "args": {
                            "to": "alice@example.com",
                            "subject": "Test",
                            "body": "Hello",
                        },
                        "id": "call-1",
                    }
                ],
            )

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools, **kwargs):
            assert tools == [write_tool]
            assert kwargs.get("tool_choice") == "required"
            return FakeBoundLLM()

    monkeypatch.setattr(action_agent, "create_chat_model", FakeChatOpenAI)

    created = {}
    action_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    def fake_create_pending_action(db, **kwargs):
        import hashlib
        import json

        created.update(kwargs)
        canonical_arguments = json.dumps(
            kwargs["arguments"],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        )
        return SimpleNamespace(
            id=action_id,
            connector_connection_id=kwargs["connection_id"],
            conversation_id=kwargs["conversation_id"],
            provider=kwargs["provider"],
            tool_name=kwargs["tool_name"],
            operation_type=kwargs["operation_type"],
            summary="gmail · GMAIL_SEND_EMAIL — to: alice@example.com; subject: Test",
            arguments=kwargs["arguments"],
            arguments_sha256=hashlib.sha256(
                canonical_arguments.encode("utf-8")
            ).hexdigest(),
            status="pending_approval",
            requested_at=now,
            expires_at=now + timedelta(minutes=15),
        )

    monkeypatch.setattr(
        action_agent,
        "create_pending_action",
        fake_create_pending_action,
    )

    result = action_agent.run_tools_actions_agent(
        object(),
        uuid.uuid4(),
        "Send an email to alice@example.com with subject Test",
        conversation_id=conversation_id,
    )

    assert result["status"] == "completed"
    assert result["data"]["executed"] is False
    assert result["data"]["reason"] == "approval_required"
    assert result["data"]["pending_action"]["id"] == str(action_id)
    assert created["conversation_id"] == conversation_id
    assert created["operation_type"] == "write"
    assert created["arguments"]["recipient_email"] == "alice@example.com"
    assert write_tool.invoked is False


def test_gmail_fetch_emails_defaults_to_primary_inbox():
    from app.agents.tools_agent.agent import _normalize_tool_arguments

    assert _normalize_tool_arguments(
        "GMAIL_FETCH_EMAILS",
        {"query": None, "max_results": 3},
        user_query="Fetch my 3 most recent emails",
    ) == {"query": "in:inbox category:primary", "max_results": 3}


def test_gmail_fetch_emails_preserves_explicit_search_query():
    from app.agents.tools_agent.agent import _normalize_tool_arguments

    assert _normalize_tool_arguments(
        "GMAIL_FETCH_EMAILS",
        {"query": "category:promotions newer_than:7d"},
    ) == {"query": "category:promotions newer_than:7d"}


def test_gmail_list_messages_defaults_to_primary_inbox():
    from app.agents.tools_agent.agent import _normalize_tool_arguments

    assert _normalize_tool_arguments(
        "GMAIL_LIST_MESSAGES",
        {"user_id": "me", "q": None, "page_token": None, "max_results": 3},
    ) == {
        "user_id": "me",
        "q": "in:inbox category:primary",
        "page_token": None,
        "max_results": 3,
    }


def test_gmail_list_messages_preserves_non_null_query():
    from app.agents.tools_agent.agent import _normalize_tool_arguments

    assert _normalize_tool_arguments(
        "GMAIL_LIST_MESSAGES",
        {"user_id": "me", "q": "newer_than:7d", "max_results": 3},
    ) == {
        "user_id": "me",
        "q": "newer_than:7d",
        "max_results": 3,
    }


def test_gmail_read_request_limits_discovery_to_gmail(monkeypatch):
    import uuid
    from types import SimpleNamespace

    from app.agents.tools_agent import agent as action_agent

    discovery_calls = []
    read_tool = SimpleNamespace(
        name="GMAIL_FETCH_EMAILS", description="Fetch emails", args_schema=None
    )

    def fake_discover(db, user_id, *, providers=None, include_writes=False):
        discovery_calls.append((providers, include_writes))
        return [read_tool]

    monkeypatch.setattr(action_agent, "discover_composio_tools", fake_discover)
    monkeypatch.setattr(action_agent.settings, "openai_api_key", "test-key")

    class FakeBoundLLM:
        def invoke(self, messages):
            return SimpleNamespace(content="No results", tool_calls=[])

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools, **kwargs):
            return FakeBoundLLM()

    monkeypatch.setattr(action_agent, "create_chat_model", FakeChatOpenAI)

    action_agent.run_tools_actions_agent(
        object(),
        uuid.uuid4(),
        "Fetch the 3 most recent emails from my connected Gmail account",
    )

    assert discovery_calls == [(["gmail"], False)]


def test_gmail_requested_count_clamps_model_page_size():
    from app.agents.tools_agent.agent import _normalize_tool_arguments

    result = _normalize_tool_arguments(
        "GMAIL_LIST_MESSAGES",
        {"max_results": 10, "q": None},
        user_query="Fetch the 3 most recent emails from my connected Gmail account",
    )

    assert result == {"max_results": 3, "q": "in:inbox category:primary"}


def test_generic_recent_email_request_is_forced_to_use_connected_read_tool(monkeypatch):
    import uuid
    from types import SimpleNamespace

    from app.agents.tools_agent import agent as action_agent

    class FakeTool:
        name = "GMAIL_FETCH_EMAILS"
        description = "Fetch emails from the connected Gmail account"
        args_schema = {"type": "object", "properties": {"query": {"type": "string"}}}
        metadata = {"provider": "gmail"}

    tool = FakeTool()
    discovery = {}
    monkeypatch.setattr(
        action_agent, "get_connected_providers", lambda db, user_id: ["gmail"]
    )

    def fake_discover(db, user_id, *, providers=None, include_writes=False):
        discovery["providers"] = providers
        return [tool]

    monkeypatch.setattr(action_agent, "discover_composio_tools", fake_discover)
    monkeypatch.setattr(action_agent.settings, "openai_api_key", "test-key")

    class FakeBoundLLM:
        def invoke(self, messages):
            return SimpleNamespace(content="", tool_calls=[])

    class FakeModel:
        def bind_tools(self, tools, **kwargs):
            assert tools == [tool]
            assert kwargs.get("tool_choice") == "required"
            return FakeBoundLLM()

    monkeypatch.setattr(action_agent, "create_chat_model", lambda **kwargs: FakeModel())

    result = action_agent.run_tools_actions_agent(
        object(), uuid.uuid4(), "Find my three most recent emails and summarize them."
    )

    assert discovery["providers"] == ["gmail"]
    assert result["status"] == "failed"
    assert result["error"] == "connected_read_tool_not_invoked"


def test_explicit_approval_request_allows_persisting_pending_gmail_action():
    from app.agents.tools_agent.agent import _explicit_write_authorized

    query = (
        "Send a test email to shubhamp1251@gmail.com. "
        "Do not send immediately. Create the email action and ask for my approval."
    )
    assert _explicit_write_authorized(query, "GMAIL_SEND_EMAIL") is True


def test_write_request_without_explicit_approval_or_execution_is_not_authorized():
    from app.agents.tools_agent.agent import _explicit_write_authorized

    assert (
        _explicit_write_authorized(
            "Only show me a preview of an email; do not send it.",
            "GMAIL_SEND_EMAIL",
        )
        is False
    )


def test_write_request_with_only_do_not_send_is_not_authorized():
    from app.agents.tools_agent.agent import _explicit_write_authorized

    assert (
        _explicit_write_authorized(
            "Do not send an email.",
            "GMAIL_SEND_EMAIL",
        )
        is False
    )


def test_tools_agent_uses_generic_slack_read_intent_and_operation_matching():
    from app.agents.tools_agent import agent as action_agent

    assert action_agent._requires_connected_read(
        "Fetch the channels from my Slack workspace"
    )
    assert (
        action_agent._requested_write_operation(
            "Post this message to the Slack general channel", "slack"
        )
        == "POST"
    )
    assert action_agent._tool_matches_requested_operation("SLACK_SEND_MESSAGE", "POST")
    assert not action_agent._tool_matches_requested_operation(
        "SLACK_CREATE_CHANNEL", "POST"
    )


def test_explicitly_selected_read_action_is_not_reclassified_by_query_verbs(
    monkeypatch,
):
    import uuid
    from types import SimpleNamespace

    from app.agents.tools_agent import agent as action_agent

    user_id = uuid.uuid4()
    connection_id = uuid.uuid4()
    connection = SimpleNamespace(
        id=connection_id,
        user_id=user_id,
        provider="gmail",
        purpose="general",
        status="connected",
        connected_account_id="connected-account-1",
    )

    class FakeDB:
        def scalar(self, statement):
            return connection

    class FakeTool:
        name = "GMAIL_FETCH_EMAILS"
        description = "Fetch emails from the connected inbox"
        args_schema = None
        metadata = {"connector_connection_id": str(connection_id), "provider": "gmail"}
        invoked = False

        def invoke(self, arguments):
            self.invoked = True
            return {"messages": [{"id": "message-1", "subject": "Refund update"}]}

    read_tool = FakeTool()
    discovery_calls = []

    def fake_discover(
        db,
        discovered_user_id,
        *,
        providers=None,
        include_writes=False,
        connection_id=None,
    ):
        discovery_calls.append(
            {
                "user_id": discovered_user_id,
                "providers": providers,
                "include_writes": include_writes,
                "connection_id": connection_id,
            }
        )
        return [read_tool]

    monkeypatch.setattr(action_agent, "discover_composio_tools", fake_discover)
    monkeypatch.setattr(action_agent.settings, "openai_api_key", "test-key")

    class FakeBoundLLM:
        def __init__(self):
            self.calls = 0

        def invoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                return SimpleNamespace(
                    content="",
                    tool_calls=[{"name": "GMAIL_FETCH_EMAILS", "args": {}}],
                )
            return SimpleNamespace(
                content="Found one refund update email.", tool_calls=[]
            )

    bound_llm = FakeBoundLLM()

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools, **kwargs):
            assert tools == [read_tool]
            return bound_llm

    monkeypatch.setattr(action_agent, "create_chat_model", FakeChatOpenAI)

    result = action_agent.run_tools_actions_agent(
        FakeDB(),
        user_id,
        "Please send me the list of my latest Gmail emails.",
        selected_connection_id=connection_id,
        selected_action_name="GMAIL_FETCH_EMAILS",
    )

    assert result["status"] == "completed"
    assert result["summary"] == "Found one refund update email."
    assert read_tool.invoked is True
    assert discovery_calls == [
        {
            "user_id": user_id,
            "providers": ["gmail"],
            "include_writes": False,
            "connection_id": connection_id,
        }
    ]
