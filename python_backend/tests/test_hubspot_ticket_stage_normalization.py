import pytest

from app.services.pending_action_service import (
    _normalize_hubspot_ticket_stage_arguments,
)


@pytest.mark.parametrize(
    ("label", "stage_id"),
    [
        ("New", "1"),
        ("NEW", "1"),
        ("In Progress", "4609962706"),
        ("Pending", "4609962707"),
        ("Resolved", "4609962708"),
        ("Closed", "4"),
    ],
)
def test_create_ticket_resolves_stage_labels(label, stage_id):
    result = _normalize_hubspot_ticket_stage_arguments(
        "HUBSPOT_CREATE_TICKET",
        {"properties": {"subject": "Test", "hs_pipeline_stage": label}},
    )
    assert result["properties"]["hs_pipeline_stage"] == stage_id


def test_update_ticket_preserves_valid_stage_id():
    result = _normalize_hubspot_ticket_stage_arguments(
        "HUBSPOT_UPDATE_TICKET", {"hs_pipeline_stage": "4609962706"}
    )
    assert result["hs_pipeline_stage"] == "4609962706"


def test_unknown_stage_is_rejected():
    with pytest.raises(ValueError, match="Unsupported HubSpot ticket stage"):
        _normalize_hubspot_ticket_stage_arguments(
            "HUBSPOT_CREATE_TICKET", {"properties": {"hs_pipeline_stage": "NEW_STATUS"}}
        )


def test_non_default_pipeline_is_rejected_for_label_mapping():
    with pytest.raises(ValueError, match="configured only.*pipeline 0"):
        _normalize_hubspot_ticket_stage_arguments(
            "HUBSPOT_UPDATE_TICKET",
            {"hs_pipeline": "1", "hs_pipeline_stage": "New"},
        )


def test_other_actions_are_unchanged():
    arguments = {"hs_pipeline_stage": "NEW"}
    assert _normalize_hubspot_ticket_stage_arguments("HUBSPOT_CREATE_NOTE", arguments) is arguments


@pytest.mark.parametrize(
    ("status", "stage_id"),
    [
        ("New", "1"),
        ("In Progress", "4609962706"),
        ("Pending", "4609962707"),
        ("Resolved", "4609962708"),
        ("Closed", "4"),
        ("4609962706", "4609962706"),
    ],
)
@pytest.mark.parametrize("location", ["root", "properties"])
def test_update_ticket_translates_status_to_hs_pipeline_stage(status, stage_id, location):
    arguments = (
        {"status": status, "ticketId": "352130405076"}
        if location == "root"
        else {"properties": {"status": status}, "ticketId": "352130405076"}
    )

    result = _normalize_hubspot_ticket_stage_arguments(
        "HUBSPOT_UPDATE_TICKET", arguments
    )

    target = result if location == "root" else result["properties"]
    assert target["hs_pipeline_stage"] == stage_id
    assert "status" not in target


def test_update_ticket_rejects_unknown_status_instead_of_forwarding_it():
    with pytest.raises(ValueError, match="Unsupported HubSpot ticket stage"):
        _normalize_hubspot_ticket_stage_arguments(
            "HUBSPOT_UPDATE_TICKET", {"properties": {"status": "In Review"}}
        )


def test_update_ticket_rejects_conflicting_status_and_stage():
    with pytest.raises(ValueError, match="Conflicting HubSpot ticket stage"):
        _normalize_hubspot_ticket_stage_arguments(
            "HUBSPOT_UPDATE_TICKET",
            {"properties": {"status": "In Progress", "hs_pipeline_stage": "1"}},
        )