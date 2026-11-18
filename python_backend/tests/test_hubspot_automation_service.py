from types import SimpleNamespace

import pytest

from app.services.hubspot_automation_service import (
    build_hubspot_automation_arguments,
    hubspot_rule_validation_arguments,
)


def test_create_ticket_uses_incoming_ticket_context_and_pending_stage():
    ticket = SimpleNamespace(subject="Cannot log in", body="Login endpoint returns 500")
    result = build_hubspot_automation_arguments(
        "HUBSPOT_CREATE_TICKET",
        {"subject": "", "description": "", "stage": "pending"},
        ticket=ticket,
    )

    assert result == {
        "subject": "Cannot log in",
        "content": "Login endpoint returns 500",
        "hs_pipeline": "0",
        "hs_pipeline_stage": "4609962707",
    }
    assert "properties" not in result


def test_create_ticket_respects_custom_subject_description_and_stage():
    result = build_hubspot_automation_arguments(
        "HUBSPOT_CREATE_TICKET",
        {
            "subject": "Escalated issue",
            "description": "Created by automation",
            "stage": "in progress",
        },
    )

    assert result["subject"] == "Escalated issue"
    assert result["content"] == "Created by automation"
    assert result["hs_pipeline_stage"] == "4609962706"
    assert "properties" not in result


def test_update_ticket_builds_only_selected_properties():
    result = build_hubspot_automation_arguments(
        "HUBSPOT_UPDATE_TICKET",
        {
            "hubspot_ticket_id": "987654",
            "subject": "Updated subject",
            "description": "",
            "stage": "resolved",
        },
    )

    assert result == {
        "ticket_id": "987654",
        "properties": {
            "subject": "Updated subject",
            "hs_pipeline_stage": "4609962708",
            "hs_pipeline": "0",
        },
    }


def test_update_ticket_requires_at_least_one_property():
    with pytest.raises(ValueError, match="at least one"):
        build_hubspot_automation_arguments(
            "HUBSPOT_UPDATE_TICKET",
            {"hubspot_ticket_id": "987654"},
        )


def test_note_generates_timestamp_and_trusted_ticket_association():
    result = build_hubspot_automation_arguments(
        "HUBSPOT_CREATE_NOTE",
        {"hubspot_ticket_id": "987654", "note_body": "Internal investigation notes"},
    )

    assert result["hs_note_body"] == "Internal investigation notes"
    assert result["hs_timestamp"].endswith("Z")
    assert result["associations"] == [
        {
            "to": {"id": "987654"},
            "types": [
                {
                    "associationCategory": "HUBSPOT_DEFINED",
                    "associationTypeId": 228,
                }
            ],
        }
    ]


@pytest.mark.parametrize(
    ("tool_name", "config"),
    [
        ("HUBSPOT_CREATE_TICKET", {"stage": "pending"}),
        ("HUBSPOT_UPDATE_TICKET", {"hubspot_ticket_id": "987654", "stage": "pending"}),
        ("HUBSPOT_CREATE_NOTE", {"hubspot_ticket_id": "987654", "note_body": "Note"}),
    ],
)
def test_rule_validation_arguments_are_provider_shaped(tool_name, config):
    result = hubspot_rule_validation_arguments(tool_name, config)
    assert isinstance(result, dict)


def test_update_rule_validation_rejects_no_op_configuration():
    with pytest.raises(ValueError, match="at least one"):
        hubspot_rule_validation_arguments(
            "HUBSPOT_UPDATE_TICKET",
            {"hubspot_ticket_id": "987654"},
        )
