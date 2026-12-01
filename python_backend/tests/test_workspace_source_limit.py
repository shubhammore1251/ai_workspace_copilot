import uuid
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.api.files import MAX_WORKSPACE_SOURCES, reserve_workspace_source_slot


def test_workspace_source_slot_returns_current_count_below_limit():
    user_id = uuid.uuid4()
    db = Mock()
    db.scalar.side_effect = [user_id, None, 19]

    assert reserve_workspace_source_slot(db, user_id) == 19
    assert db.scalar.call_count == 3


def test_workspace_source_slot_rejects_at_limit():
    user_id = uuid.uuid4()
    db = Mock()
    db.scalar.side_effect = [user_id, None, MAX_WORKSPACE_SOURCES]

    with pytest.raises(HTTPException) as exc_info:
        reserve_workspace_source_slot(db, user_id)

    assert exc_info.value.status_code == 429
    assert exc_info.value.detail == {
        "code": "USAGE_LIMIT_REACHED",
        "metric": "workspace_documents",
        "message": "Workspace document limit reached.",
        "used": MAX_WORKSPACE_SOURCES,
        "limit": MAX_WORKSPACE_SOURCES,
        "remaining": 0,
        "timezone": "UTC",
    }


def test_workspace_source_slot_rejects_missing_user():
    db = Mock()
    db.scalar.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        reserve_workspace_source_slot(db, uuid.uuid4())

    assert exc_info.value.status_code == 401
    assert db.scalar.call_count == 1
