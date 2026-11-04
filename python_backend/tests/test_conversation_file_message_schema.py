import uuid

import pytest
from pydantic import ValidationError

from app.schemas.conversations import MessageCreate


def test_message_create_accepts_uploaded_file_ids():
    file_ids = [uuid.uuid4(), uuid.uuid4()]

    payload = MessageCreate(content="Review these documents", file_ids=file_ids)

    assert payload.file_ids == file_ids


def test_message_create_defaults_to_no_files():
    payload = MessageCreate(content="What is our refund policy?")

    assert payload.file_ids == []


def test_message_create_limits_files_per_message():
    with pytest.raises(ValidationError):
        MessageCreate(
            content="Review these files",
            file_ids=[uuid.uuid4() for _ in range(11)],
        )
