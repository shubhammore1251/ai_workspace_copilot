from app.agents.tools_agent.agent import _normalize_tool_arguments


def test_hubspot_ticket_search_omits_null_after_cursor():
    result = _normalize_tool_arguments(
        "HUBSPOT_SEARCH_TICKETS",
        {"after": None, "limit": 20, "filterGroups": []},
    )
    assert "after" not in result
    assert result["limit"] == 20


def test_hubspot_ticket_search_preserves_cursor():
    result = _normalize_tool_arguments(
        "HUBSPOT_SEARCH_TICKETS",
        {"after": "cursor-123", "limit": 20},
    )
    assert result["after"] == "cursor-123"


def test_other_hubspot_actions_do_not_change_null_after():
    result = _normalize_tool_arguments("HUBSPOT_LIST_TICKETS", {"after": None})
    assert "after" in result and result["after"] is None
