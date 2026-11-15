from app.tools.registry import AUTOMATION_ACTION_ALLOWLIST


def test_automation_builder_exposes_only_curated_actions():
    assert AUTOMATION_ACTION_ALLOWLIST["gmail"] == {
        "GMAIL_FETCH_EMAILS",
        "GMAIL_SEND_EMAIL",
        "GMAIL_SEND_DRAFT",
    }
    assert AUTOMATION_ACTION_ALLOWLIST["slack"] == {
        "SLACK_LIST_CONVERSATIONS",
        "SLACK_FETCH_CONVERSATION_HISTORY",
        "SLACK_CHAT_POST_MESSAGE",
    }
    assert AUTOMATION_ACTION_ALLOWLIST["hubspot"] == {
        "HUBSPOT_CREATE_NOTE",
        "HUBSPOT_CREATE_TICKET",
        "HUBSPOT_UPDATE_TICKET",
    }


def test_hubspot_read_and_admin_actions_are_not_automation_options():
    allowed = AUTOMATION_ACTION_ALLOWLIST["hubspot"]
    assert "HUBSPOT_SEARCH_TICKETS" not in allowed
    assert "HUBSPOT_GET_TICKET" not in allowed
    assert "HUBSPOT_LIST_DEALS" not in allowed
    assert "HUBSPOT_RETRIEVE_OWNERS" not in allowed
