import pytest
from pydantic import ValidationError

from app.schemas.pending_actions import PendingActionRevisionRequest


def test_revision_request_requires_current_payload_hash_and_arguments():
    payload = PendingActionRevisionRequest(
        expected_arguments_sha256="a" * 64,
        arguments={"subject": "Updated subject", "body": "Updated body"},
    )
    assert payload.expected_arguments_sha256 == "a" * 64
    assert payload.arguments["subject"] == "Updated subject"


def test_revision_request_rejects_missing_payload_hash():
    with pytest.raises(ValidationError):
        PendingActionRevisionRequest(arguments={"body": "Updated body"})


def test_revision_request_rejects_malformed_payload_hash():
    with pytest.raises(ValidationError):
        PendingActionRevisionRequest(
            expected_arguments_sha256="not-a-sha256",
            arguments={"body": "Updated body"},
        )
