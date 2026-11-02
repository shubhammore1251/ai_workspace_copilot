from app.schemas.integrations import WebhookTicketPayload


def test_callback_url_is_optional_for_backward_compatibility():
    payload = WebhookTicketPayload(
        external_ticket_id="EXT-1",
        subject="A customer question",
        body="Please explain the support policy.",
    )
    assert payload.callback_url is None


def test_https_callback_url_is_accepted():
    payload = WebhookTicketPayload(
        external_ticket_id="EXT-2",
        subject="A customer question",
        body="Please explain the support policy.",
        callback_url="https://support.example.com/api/reply",
    )
    assert payload.callback_url == "https://support.example.com/api/reply"
