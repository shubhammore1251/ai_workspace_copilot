from types import SimpleNamespace

import pytest

from app.services.automation_service import conditions_match, validate_conditions


def ticket(**overrides):
    values = {
        "category": "payment_issue",
        "priority": "urgent",
        "status": "open",
        "source": "email",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_empty_conditions_match_every_ticket():
    assert conditions_match({"logic": "all", "rules": []}, ticket())


def test_all_conditions_require_every_rule_to_match():
    conditions = {
        "logic": "all",
        "rules": [
            {"field": "category", "operator": "equals", "value": "payment_issue"},
            {"field": "priority", "operator": "equals", "value": "urgent"},
        ],
    }
    assert conditions_match(conditions, ticket())
    assert not conditions_match(conditions, ticket(priority="normal"))


def test_any_conditions_match_when_one_rule_matches():
    conditions = {
        "logic": "any",
        "rules": [
            {"field": "category", "operator": "equals", "value": "orders"},
            {"field": "priority", "operator": "equals", "value": "urgent"},
        ],
    }
    assert conditions_match(conditions, ticket())


def test_string_conditions_are_case_insensitive_and_support_contains():
    conditions = {
        "logic": "all",
        "rules": [{"field": "category", "operator": "contains", "value": "PAYMENT"}],
    }
    assert conditions_match(conditions, ticket())


def test_empty_field_operators():
    assert conditions_match(
        {"logic": "all", "rules": [{"field": "category", "operator": "is_not_empty"}]},
        ticket(),
    )
    assert conditions_match(
        {"logic": "all", "rules": [{"field": "category", "operator": "is_empty"}]},
        ticket(category=None),
    )


@pytest.mark.parametrize(
    "conditions",
    [
        {"logic": "xor", "rules": []},
        {"logic": "all", "rules": [{"field": "customer_email", "operator": "equals", "value": "x"}]},
        {"logic": "all", "rules": [{"field": "priority", "operator": "regex", "value": "urgent"}]},
        {"logic": "all", "rules": "not-a-list"},
    ],
)
def test_invalid_conditions_are_rejected(conditions):
    with pytest.raises(ValueError):
        validate_conditions(conditions)


def test_too_many_conditions_are_rejected():
    with pytest.raises(ValueError):
        validate_conditions({
            "logic": "all",
            "rules": [{"field": "priority", "operator": "equals", "value": "urgent"}] * 21,
        })


