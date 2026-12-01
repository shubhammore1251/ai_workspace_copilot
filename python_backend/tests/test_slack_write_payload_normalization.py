from types import SimpleNamespace

from app.agents.tools_agent.agent import (
    _normalize_slack_message_arguments,
    _generate_slack_message_content,
    _current_user_request,
)


def test_slack_message_alias_is_normalized_to_schema_field():
    tool = SimpleNamespace(
        args_schema={
            "type": "object",
            "properties": {
                "channel": {"type": "string"},
                "text": {"type": "string"},
            },
            "required": ["channel", "text"],
        }
    )
    result = _normalize_slack_message_arguments(
        tool,
        {"channel": "C123", "message_text": "Payment investigation update"},
    )
    assert result == {
        "channel": "C123",
        "text": "Payment investigation update",
    }


def test_slack_message_normalization_supports_markdown_text_schema():
    tool = SimpleNamespace(
        args_schema={
            "type": "object",
            "properties": {
                "channel": {"type": "string"},
                "markdown_text": {"type": "string"},
            },
            "required": ["channel", "markdown_text"],
        }
    )
    result = _normalize_slack_message_arguments(
        tool,
        {"channel_id": "C123", "content": "A concise update"},
    )
    assert result == {
        "channel": "C123",
        "markdown_text": "A concise update",
    }


def test_slack_generation_rejects_placeholder_content():
    class FakeModel:
        def invoke(self, messages):
            return SimpleNamespace(content=": ")

    assert _generate_slack_message_content(FakeModel(), "Post a status update") is None


def test_slack_generation_returns_meaningful_content():
    class FakeModel:
        def invoke(self, messages):
            return SimpleNamespace(content="The payment investigation is in progress.")

    assert (
        _generate_slack_message_content(FakeModel(), "Post a status update")
        == "The payment investigation is in progress."
    )


def test_revision_parser_uses_only_requested_changes_not_prefilled_snapshot():
    query = (
        "CURRENT USER REQUEST (authoritative):\n"
        "Please revise this gmail action. Current proposed details:\n"
        "Subject: Old subject\nBody: Old body\n"
        "My requested changes: Change the subject to New subject."
        "\n\nREVISION TARGET (trusted persisted action data):\n"
        "Current payload JSON follows."
    )
    assert _current_user_request(query) == "Change the subject to New subject."
