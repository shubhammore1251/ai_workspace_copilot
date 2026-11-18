from app.tools.registry import ACTION_CATALOG, AUTOMATION_ACTION_ALLOWLIST


def test_automation_builder_exposes_only_curated_write_actions():
    assert AUTOMATION_ACTION_ALLOWLIST["gmail"] == {
        "GMAIL_SEND_EMAIL",
        "GMAIL_SEND_DRAFT",
    }
    assert AUTOMATION_ACTION_ALLOWLIST["slack"] == {
        "SLACK_CHAT_POST_MESSAGE",
    }
    assert AUTOMATION_ACTION_ALLOWLIST["hubspot"] == {
        "HUBSPOT_CREATE_NOTE",
        "HUBSPOT_CREATE_TICKET",
        "HUBSPOT_UPDATE_TICKET",
    }


def test_read_actions_remain_available_to_ticket_assistant_catalog():
    # These actions remain in the shared integration catalog for Ticket Chat.
    # They are excluded only from the automation-specific allowlist.
    assert "GMAIL_FETCH_EMAILS" in ACTION_CATALOG
    assert "SLACK_LIST_CONVERSATIONS" in ACTION_CATALOG
    assert "SLACK_FETCH_CONVERSATION_HISTORY" in ACTION_CATALOG

    assert ACTION_CATALOG["GMAIL_FETCH_EMAILS"]["ticket_assistant"] is True
    assert ACTION_CATALOG["SLACK_LIST_CONVERSATIONS"]["ticket_assistant"] is True
    assert (
        ACTION_CATALOG["SLACK_FETCH_CONVERSATION_HISTORY"]["ticket_assistant"] is True
    )

    assert "GMAIL_FETCH_EMAILS" not in AUTOMATION_ACTION_ALLOWLIST["gmail"]
    assert "SLACK_LIST_CONVERSATIONS" not in AUTOMATION_ACTION_ALLOWLIST["slack"]
    assert (
        "SLACK_FETCH_CONVERSATION_HISTORY" not in AUTOMATION_ACTION_ALLOWLIST["slack"]
    )


def test_all_current_hubspot_automation_actions_remain_available():
    allowed = AUTOMATION_ACTION_ALLOWLIST["hubspot"]
    assert allowed == {
        "HUBSPOT_CREATE_NOTE",
        "HUBSPOT_CREATE_TICKET",
        "HUBSPOT_UPDATE_TICKET",
    }
