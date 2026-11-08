import base64
from types import SimpleNamespace

from app.services.gmail_result_normalizer import (
    _apply_gmail_count_from_schema,
    _normalize_gmail_result,
    _requested_gmail_count,
)


def test_recent_email_count_is_extracted_from_natural_language():
    assert _requested_gmail_count("Find my 3 most recent emails") == 3
    assert _requested_gmail_count("Show the 12 latest messages") == 12
    assert _requested_gmail_count("Show my emails") is None


def test_requested_gmail_count_is_applied_to_supported_schema_field():
    tool = SimpleNamespace(
        args_schema={"type": "object", "properties": {"max_results": {"type": "integer"}}}
    )
    assert _apply_gmail_count_from_schema(
        "GMAIL_FETCH_EMAILS",
        {"query": "in:inbox"},
        tool,
        "Find my 3 most recent emails",
    ) == {"query": "in:inbox", "max_results": 3}


def test_gmail_payload_headers_and_base64_html_are_normalized():
    html = "<html><head><title>not the subject</title></head><body><p>Hello <b>there</b></p></body></html>"
    encoded = base64.urlsafe_b64encode(html.encode()).decode().rstrip("=")
    result = _normalize_gmail_result({
        "messages": [{
            "id": "message-1",
            "threadId": "thread-1",
            "snippet": "Hello there",
            "payload": {
                "mimeType": "text/html",
                "headers": [
                    {"name": "From", "value": "sender@example.com"},
                    {"name": "Subject", "value": "Actual subject"},
                    {"name": "Date", "value": "Sat, 08 Nov 2026 10:00:00 +0000"},
                ],
                "body": {"data": encoded},
            },
        }]
    })
    message = result["messages"][0]
    assert message["from"] == "sender@example.com"
    assert message["subject"] == "Actual subject"
    assert message["date"] == "Sat, 08 Nov 2026 10:00:00 +0000"
    assert message["body"] == "Hello there"
    assert "<html>" not in message["body"]


def test_single_gmail_message_shape_is_normalized():
    result = _normalize_gmail_result({
        "id": "message-2",
        "headers": {"From": "a@example.com", "Subject": "Hello", "Date": "Today"},
        "body": "<p>Readable body</p>",
    })
    assert result["message"]["from"] == "a@example.com"
    assert result["message"]["subject"] == "Hello"
    assert result["message"]["body"] == "Readable body"
