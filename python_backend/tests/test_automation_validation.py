from types import SimpleNamespace

import pytest

from app.services import automation_validation


class FakeTools:
    def __init__(self, tools):
        self._tools = tools
        self.request = None

    def get(self, user_id, *, tools):
        self.request = (user_id, tools)
        return self._tools


class FakeClient:
    def __init__(self, tools):
        self.tools = tools


def test_validates_arguments_against_connected_action_schema(monkeypatch):
    tools = FakeTools([{
        "name": "SLACK_SEND_MESSAGE",
        "input_schema": {
            "type": "object",
            "properties": {
                "channel": {"type": "string", "minLength": 1},
                "text": {"type": "string", "maxLength": 4000},
            },
            "required": ["channel", "text"],
            "additionalProperties": False,
        },
    }])
    monkeypatch.setattr(automation_validation, "get_composio_client", lambda: FakeClient(tools))
    connection = SimpleNamespace(composio_user_id="user-123")

    result = automation_validation.validate_automation_arguments(
        connection, "SLACK_SEND_MESSAGE", {"channel": "C123", "text": "Hello"}
    )

    assert result == {"channel": "C123", "text": "Hello"}
    assert tools.request == ("user-123", ["SLACK_SEND_MESSAGE"])


def test_rejects_unknown_action_arguments(monkeypatch):
    tools = FakeTools([{
        "name": "SLACK_SEND_MESSAGE",
        "input_schema": {
            "type": "object",
            "properties": {"channel": {"type": "string"}},
            "required": ["channel"],
            "additionalProperties": False,
        },
    }])
    monkeypatch.setattr(automation_validation, "get_composio_client", lambda: FakeClient(tools))

    with pytest.raises(ValueError, match="Invalid action input"):
        automation_validation.validate_automation_arguments(
            SimpleNamespace(composio_user_id="user-123"),
            "SLACK_SEND_MESSAGE",
            {"channel": "C123", "malicious": {"nested": True}},
        )


def test_rejects_oversized_or_deep_json_arguments():
    with pytest.raises(ValueError, match="32 KB"):
        automation_validation._check_json_limits({"payload": "x" * 33_000})

    nested = value = {}
    for _ in range(14):
        value["nested"] = {}
        value = value["nested"]
    with pytest.raises(ValueError, match="nested too deeply"):
        automation_validation._check_json_limits(nested)



@pytest.mark.parametrize("value", ["", "   "])
def test_rejects_blank_required_action_strings(monkeypatch, value):
    tools = FakeTools([{
        "name": "SLACK_SEND_MESSAGE",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    }])
    monkeypatch.setattr(automation_validation, "get_composio_client", lambda: FakeClient(tools))

    with pytest.raises(ValueError, match="cannot be blank"):
        automation_validation.validate_automation_arguments(
            SimpleNamespace(composio_user_id="user-123"),
            "SLACK_SEND_MESSAGE",
            {"text": value},
        )


def test_rejects_blank_required_nested_action_values(monkeypatch):
    tools = FakeTools([{
        "name": "HUBSPOT_CREATE_TICKET",
        "input_schema": {
            "type": "object",
            "properties": {
                "properties": {
                    "type": "object",
                    "properties": {"subject": {"type": "string"}},
                    "required": ["subject"],
                }
            },
            "required": ["properties"],
        },
    }])
    monkeypatch.setattr(automation_validation, "get_composio_client", lambda: FakeClient(tools))

    with pytest.raises(ValueError, match="properties.subject"):
        automation_validation.validate_automation_arguments(
            SimpleNamespace(composio_user_id="user-123"),
            "HUBSPOT_CREATE_TICKET",
            {"properties": {"subject": "   "}},
        )
