from app.tools.registry import catalog_action


def test_catalog_exposes_only_reviewed_gmail_and_slack_actions():
    assert catalog_action("GMAIL_FETCH_EMAILS", "gmail")["label"] == "Fetch emails"
    assert catalog_action("GMAIL_SEND_EMAIL", "gmail")["label"] == "Send email"
    assert catalog_action("SLACK_CHAT_POST_MESSAGE", "slack")["label"] == "Post message"
    assert catalog_action("SLACK_LIST_CONVERSATIONS", "slack")["label"] == "List channels"


def test_catalog_rejects_unreviewed_actions_and_provider_mismatch():
    assert catalog_action("SLACK_DELETE_CHANNEL", "slack") is None
    assert catalog_action("GMAIL_SEND_EMAIL", "slack") is None
    assert catalog_action("GMAIL_DELETE_MESSAGE", "gmail") is None
