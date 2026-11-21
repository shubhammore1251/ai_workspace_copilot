from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.hubspot_note_service import bind_hubspot_note_to_ticket
from app.tools.registry import catalog_action, classify_tool_name, provider_for_tool_name


class FakeDB:
    def __init__(self, rows):
        self.rows = iter(rows)

    def scalar(self, _query):
        return next(self.rows)


def test_hubspot_create_note_is_allowlisted_as_write():
    action = catalog_action("HUBSPOT_CREATE_NOTE", "hubspot")

    assert action is not None
    assert action["label"] == "Add internal ticket note"
    assert provider_for_tool_name("HUBSPOT_CREATE_NOTE") == "hubspot"
    assert classify_tool_name("HUBSPOT_CREATE_NOTE", "hubspot") == "write"


def test_hubspot_create_note_is_not_available_for_other_providers():
    assert catalog_action("HUBSPOT_CREATE_NOTE", "slack") is None


def test_note_association_is_bound_to_current_ticket_not_model_arguments():
    user_id = uuid4()
    ticket_id = uuid4()
    conversation_id = uuid4()
    external_id = "358608178929"
    conversation = SimpleNamespace(ticket_id=ticket_id)
    ticket = SimpleNamespace(
        id=ticket_id,
        user_id=user_id,
        source="hubspot",
        source_metadata={"provider": "hubspot", "external_ticket_id": external_id},
    )
    result = bind_hubspot_note_to_ticket(
        FakeDB([conversation, ticket]),
        user_id=user_id,
        ticket_conversation_id=conversation_id,
        arguments={
            "hs_note_body": "Investigation summary",
            "associations": [{"to": {"id": "attacker-ticket"}}],
        },
    )

    assert result["hs_note_body"] == "Investigation summary"
    assert result["hs_timestamp"].endswith("Z")
    assert result["associations"] == [
        {
            "to": {"id": external_id},
            "types": [
                {
                    "associationCategory": "HUBSPOT_DEFINED",
                    "associationTypeId": 228,
                }
            ],
        }
    ]


def test_note_can_target_explicit_hubspot_ticket_from_local_ticket():
    user_id = uuid4()
    ticket_id = uuid4()
    external_id = "358608178929"
    conversation = SimpleNamespace(ticket_id=ticket_id)
    ticket = SimpleNamespace(
        id=ticket_id,
        user_id=user_id,
        source="email",
        source_metadata={},
    )

    result = bind_hubspot_note_to_ticket(
        FakeDB([conversation, ticket]),
        user_id=user_id,
        ticket_conversation_id=uuid4(),
        arguments={
            "body": "Internal note",
            "hubspot_ticket_id": external_id,
        },
    )

    assert result["associations"][0]["to"]["id"] == external_id


def test_note_rejects_non_numeric_hubspot_ticket_id():
    user_id = uuid4()
    ticket_id = uuid4()
    conversation = SimpleNamespace(ticket_id=ticket_id)
    ticket = SimpleNamespace(
        id=ticket_id,
        user_id=user_id,
        source="email",
        source_metadata={},
    )

    with pytest.raises(ValueError, match="digits only"):
        bind_hubspot_note_to_ticket(
            FakeDB([conversation, ticket]),
            user_id=user_id,
            ticket_conversation_id=uuid4(),
            arguments={
                "body": "Internal note",
                "hubspot_ticket_id": "not-a-ticket-id",
            },
        )



def test_ticket_assistant_note_body_is_normalized_to_composio_schema():
    user_id = uuid4()
    ticket_id = uuid4()
    conversation_id = uuid4()
    external_id = "358608178929"
    conversation = SimpleNamespace(ticket_id=ticket_id)
    ticket = SimpleNamespace(
        id=ticket_id,
        user_id=user_id,
        source="email",
        source_metadata={},
    )

    result = bind_hubspot_note_to_ticket(
        FakeDB([conversation, ticket]),
        user_id=user_id,
        ticket_conversation_id=conversation_id,
        arguments={
            "body": "AI drafted internal investigation note",
            "hubspot_ticket_id": external_id,
            "associations": {"ticket_ids": ["untrusted-ticket-id"]},
        },
    )

    assert result["hs_note_body"] == "AI drafted internal investigation note"
    assert "body" not in result
    assert result["hs_timestamp"].endswith("Z")
    assert result["associations"][0]["to"]["id"] == external_id
