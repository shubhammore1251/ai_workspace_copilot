import uuid

import pytest
from pydantic import ValidationError

from app.api.automations import AutomationRuleCreate, AutomationRuleUpdate


def _create_payload(name: str) -> dict:
    return {
        "name": name,
        "trigger_event": "ticket_created",
        "connection_id": uuid.uuid4(),
        "provider": "slack",
        "tool_name": "SLACK_CHAT_POST_MESSAGE",
        "arguments_template": {"channel": "C123", "text": "New ticket"},
    }


@pytest.mark.parametrize(
    "name",
    [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        "Rule <b>urgent</b>",
        "</script>",
    ],
)
def test_create_rejects_html_tags_in_rule_name(name):
    with pytest.raises(ValidationError, match="Rule name must not contain HTML markup"):
        AutomationRuleCreate.model_validate(_create_payload(name))


@pytest.mark.parametrize(
    "name",
    [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
    ],
)
def test_update_rejects_html_tags_in_rule_name(name):
    with pytest.raises(ValidationError, match="Rule name must not contain HTML markup"):
        AutomationRuleUpdate.model_validate({"name": name})


@pytest.mark.parametrize(
    "name", ["New ticket alert", "Shubham's workflow", "R&D - urgent"]
)
def test_accepts_plain_text_rule_names(name):
    model = AutomationRuleCreate.model_validate(_create_payload(name))
    assert model.name == name


def test_trims_rule_name_whitespace():
    model = AutomationRuleCreate.model_validate(_create_payload("  New ticket alert  "))
    assert model.name == "New ticket alert"


def test_rejects_whitespace_only_rule_name():
    with pytest.raises(ValidationError, match="between 2 and 120"):
        AutomationRuleCreate.model_validate(_create_payload("   "))
