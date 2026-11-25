from datetime import datetime, timezone

from app.services.usage_limits import DEFAULT_LIMITS, utc_day_start


def test_default_usage_limits_match_portfolio_allowances():
    assert DEFAULT_LIMITS["workspace_documents"] == 20
    assert DEFAULT_LIMITS["workspace_document_size_mb"] == 20
    assert DEFAULT_LIMITS["ticket_attachments_per_request"] == 1
    assert DEFAULT_LIMITS["conversation_attachments"] == 6
    assert DEFAULT_LIMITS["tickets_per_day"] == 100
    assert DEFAULT_LIMITS["api_ingestion_batch"] == 25
    assert DEFAULT_LIMITS["email_ingestion_per_run"] == 25
    assert DEFAULT_LIMITS["chat_messages_per_conversation"] == 20
    assert DEFAULT_LIMITS["chat_messages_per_day"] == 100
    assert DEFAULT_LIMITS["successful_tool_executions_per_conversation"] == 4
    assert DEFAULT_LIMITS["automation_rules"] == 5


def test_daily_quota_boundary_is_midnight_utc_not_client_timezone():
    instant = datetime(2026, 11, 25, 18, 45, tzinfo=timezone.utc)
    assert utc_day_start(instant) == datetime(2026, 11, 25, 0, 0, tzinfo=timezone.utc)
