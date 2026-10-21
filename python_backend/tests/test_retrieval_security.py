import uuid

from app.services.retrieval_service import eligible_file_ids


class FakeScalars:
    def all(self):
        return [uuid.UUID("00000000-0000-0000-0000-000000000001")]


class FakeDB:
    def __init__(self):
        self.statement = None

    def scalars(self, statement):
        self.statement = statement
        return FakeScalars()


def test_eligible_files_query_requires_owner_completed_and_active():
    db = FakeDB()
    user_id = uuid.uuid4()

    conversation_id = uuid.uuid4()
    result = eligible_file_ids(db, user_id, conversation_id)

    assert result == ["00000000-0000-0000-0000-000000000001"]
    compiled = str(db.statement)
    assert "user_id" in compiled
    assert "conversation_id" in compiled
    assert "ingestion_status" in compiled
    assert "deletion_status" in compiled