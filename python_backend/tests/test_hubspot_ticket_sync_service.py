from app.services.hubspot_ticket_sync_service import (
    _build_list_arguments,
    _extract_records,
    _normalize_ticket,
)


def test_normalize_hubspot_ticket_properties():
    ticket = _normalize_ticket(
        {
            "id": "12345",
            "properties": {
                "subject": "Payment failed",
                "content": "Customer cannot complete checkout.",
                "hs_ticket_priority": "HIGH",
                "email": "customer@example.com",
            },
        }
    )
    assert ticket == {
        "id": "12345",
        "subject": "Payment failed",
        "body": "Customer cannot complete checkout.",
        "customer_email": "customer@example.com",
        "priority": "high",
    }


def test_normalize_ticket_rejects_missing_id_or_subject():
    assert _normalize_ticket({"id": "123"}) is None
    assert _normalize_ticket({"properties": {"subject": "No ID"}}) is None


def test_extract_records_and_pagination_cursor():
    records, cursor = _extract_records(
        {
            "data": {
                "results": [{"id": "1"}, {"id": "2"}],
                "paging": {"next": {"after": "cursor-2"}},
            }
        }
    )
    assert [record["id"] for record in records] == ["1", "2"]
    assert cursor == "cursor-2"


def test_build_list_arguments_only_uses_supported_schema_fields():
    schema = {
        "properties": {
            "limit": {"type": "integer"},
            "after": {"type": "string"},
            "properties": {"type": "array"},
        },
        "required": ["limit"],
    }
    assert _build_list_arguments(schema, "next-page") == {
        "limit": 100,
        "after": "next-page",
        "properties": [
            "subject",
            "content",
            "hs_ticket_priority",
            "hs_pipeline_stage",
            "hs_createdate",
            "hs_lastmodifieddate",
        ],
    }


def test_build_list_arguments_fails_closed_on_unknown_required_fields():
    schema = {"properties": {"limit": {"type": "integer"}}, "required": ["portal_id"]}
    assert _build_list_arguments(schema, None) is None
