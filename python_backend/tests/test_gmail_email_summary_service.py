import base64

from app.services.gmail_email_summary_service import normalize_and_summarize_gmail_result


def test_gmail_fetch_result_stores_summary_and_preserves_decoded_body():
    body = "Your workspace setup is complete. Please finish the remaining onboarding tasks. Thanks."
    encoded = base64.urlsafe_b64encode(body.encode()).decode().rstrip("=")
    result = {
        "data": {
            "messages": [
                {
                    "id": "message-123",
                    "sender": "HubSpot Onboarding <onboarding@hubspot.com>",
                    "payload": {
                        "headers": [
                            {"name": "Subject", "value": "You made it! Here's what's next."},
                            {"name": "From", "value": "HubSpot Onboarding <onboarding@hubspot.com>"},
                        ],
                        "body": {"data": encoded},
                    },
                }
            ]
        }
    }

    normalized = normalize_and_summarize_gmail_result(
        result,
        summarizer=lambda rows: ["HubSpot confirms setup is complete and asks the user to finish onboarding tasks."],
    )
    messages = normalized["data"]["messages"]
    assert len(messages) == 1
    assert messages[0]["body"] == body
    assert messages[0]["summary"].startswith("HubSpot confirms setup")


def test_gmail_fetch_result_uses_extractive_summary_when_body_is_empty():
    normalized = normalize_and_summarize_gmail_result(
        {"messages": [{"id": "m-2", "from": "alerts@example.com", "subject": "Service update", "snippet": "The service will be unavailable at 10 PM. Maintenance is expected to take 15 minutes."}]},
        summarizer=lambda rows: [""],
    )
    assert normalized["messages"][0]["summary"].startswith("The service will be unavailable")
