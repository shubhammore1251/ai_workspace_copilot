import pytest

from app.core.config import settings
from app.services.b2_storage import build_object_key


def test_build_object_key_for_conversation_upload(monkeypatch):
    monkeypatch.setattr(settings, "b2_file_prefix", "uploads")

    key = build_object_key(
        "user-123",
        "conversation-456",
        "file-789",
        "document.pdf",
    )

    assert key == "uploads/user-123/conversation-456/file-789/document.pdf"


def test_build_object_key_supports_nested_ticket_scope(monkeypatch):
    monkeypatch.setattr(settings, "b2_file_prefix", "uploads")

    key = build_object_key(
        "user-123",
        "ticket-ticket-456/ticket-conversation-789",
        "file-abc",
        "image.png",
    )

    assert key == (
        "uploads/user-123/ticket-ticket-456/ticket-conversation-789/"
        "file-abc/image.png"
    )


@pytest.mark.parametrize(
    "conversation_id",
    ["", "/conversation-1", "conversation-1/", "conversation-1//other", "../other", "conversation-1/../other", "conversation-1\\\\other"],
)
def test_build_object_key_rejects_unsafe_conversation_scope(conversation_id):
    with pytest.raises(ValueError, match="conversation_id"):
        build_object_key("user-123", conversation_id, "file-789", "document.pdf")


@pytest.mark.parametrize(
    "component,kwargs",
    [
        ("user_id", {"user_id": "../user"}),
        ("file_id", {"file_id": "file/other"}),
        ("filename", {"filename": "../document.pdf"}),
    ],
)
def test_build_object_key_rejects_unsafe_other_components(component, kwargs):
    values = {
        "user_id": "user-123",
        "conversation_id": "conversation-456",
        "file_id": "file-789",
        "filename": "document.pdf",
    }
    values.update(kwargs)

    with pytest.raises(ValueError, match=component):
        build_object_key(**values)
