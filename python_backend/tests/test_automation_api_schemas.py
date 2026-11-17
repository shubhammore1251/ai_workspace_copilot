import pytest
from pydantic import ValidationError

from app.api.automations import AutomationRuleCreate, AutomationRuleUpdate


def valid_payload(**overrides):
    payload = {
        "name": "Notify payments",
        "trigger_event": "ticket_created",
        "connection_id": "00000000-0000-0000-0000-000000000001",
        "provider": "slack",
        "tool_name": "SLACK_CHAT_POST_MESSAGE",
        "arguments_template": {"channel": "C123", "text": "{{ticket.subject}}"},
    }
    payload.update(overrides)
    return payload


def test_create_schema_accepts_and_defaults_conditions():
    payload = AutomationRuleCreate(**valid_payload())
    assert payload.conditions == {"logic": "all", "rules": []}


def test_create_schema_preserves_configured_conditions():
    conditions = {
        "logic": "all",
        "rules": [
            {"field": "category", "operator": "equals", "value": "payment_issue"}
        ],
    }
    payload = AutomationRuleCreate(**valid_payload(conditions=conditions))
    assert payload.conditions == conditions


def test_create_schema_rejects_invalid_conditions():
    with pytest.raises(ValueError):
        AutomationRuleCreate(**valid_payload(conditions={"logic": "xor", "rules": []}))


def test_update_schema_accepts_conditions():
    conditions = {
        "logic": "any",
        "rules": [{"field": "priority", "operator": "equals", "value": "urgent"}],
    }
    payload = AutomationRuleUpdate(conditions=conditions)
    assert payload.conditions == conditions


def test_update_schema_allows_omitting_conditions():
    payload = AutomationRuleUpdate(is_enabled=False)
    assert payload.model_dump(exclude_unset=True) == {"is_enabled": False}


def test_create_schema_defaults_to_approval_required_execution():
    payload = AutomationRuleCreate(**valid_payload())
    assert payload.execution_mode == "approval"


def test_create_schema_accepts_auto_mode():
    payload = AutomationRuleCreate(**valid_payload(execution_mode="auto"))
    assert payload.execution_mode == "auto"


def test_create_schema_rejects_unknown_execution_mode():
    with pytest.raises(ValidationError):
        AutomationRuleCreate(**valid_payload(execution_mode="unrestricted"))


def test_update_schema_accepts_execution_mode():
    payload = AutomationRuleUpdate(execution_mode="auto")
    assert payload.execution_mode == "auto"


def test_create_schema_trims_rule_name():
    payload = AutomationRuleCreate(**valid_payload(name="  Notify payments  "))
    assert payload.name == "Notify payments"


@pytest.mark.parametrize("name", ["", " ", "   ", "a"])
def test_create_schema_rejects_blank_or_too_short_rule_name(name):
    with pytest.raises(ValidationError):
        AutomationRuleCreate(**valid_payload(name=name))


def test_update_schema_trims_rule_name():
    assert AutomationRuleUpdate(name="  Notify payments  ").name == "Notify payments"


@pytest.mark.parametrize("name", ["", " ", "   ", "a"])
def test_update_schema_rejects_blank_or_too_short_rule_name(name):
    with pytest.raises(ValidationError):
        AutomationRuleUpdate(name=name)


def test_rule_payload_returns_persisted_execution_mode():
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from app.api.automations import _rule_payload

    now = datetime.now(timezone.utc)
    rule = SimpleNamespace(
        id="rule-id",
        name="Notify payments",
        description=None,
        trigger_event="ticket_created",
        connection_id="connection-id",
        provider="slack",
        tool_name="SLACK_CHAT_POST_MESSAGE",
        arguments_template={"channel": "C123", "text": "Ticket created"},
        conditions={"logic": "all", "rules": []},
        execution_mode="approval",
        is_enabled=True,
        created_at=now,
        updated_at=now,
    )
    assert _rule_payload(rule)["execution_mode"] == "approval"
