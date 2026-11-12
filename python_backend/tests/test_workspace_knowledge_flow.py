import uuid

from app.services.retrieval_service import eligible_file_ids


class FakeScalars:
    def __init__(self, values):
        self.values = values

    def all(self):
        return self.values


class FakeDB:
    def __init__(self):
        self.statements = []

    def scalars(self, statement):
        self.statements.append(statement)
        return FakeScalars([])


def test_workspace_eligibility_is_owner_scoped_and_conversation_independent():
    db = FakeDB()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    assert eligible_file_ids(
        db, user_id, conversation_id, scope="workspace"
    ) == []

    sql = str(db.statements[-1])
    assert "user_id" in sql
    assert "file_role" in sql
    assert "conversation_id IS NULL" in sql
    assert "ticket_conversation_id IS NULL" in sql
    assert "ingestion_status" in sql
    assert "deletion_status" in sql


def test_conversation_eligibility_excludes_workspace_files():
    db = FakeDB()
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    eligible_file_ids(db, user_id, conversation_id, scope="conversation")
    sql = str(db.statements[-1])
    # Conversation files must match the requested conversation while
    # excluding ticket-scoped attachments from this retrieval path.
    assert "file_records.conversation_id =" in sql
    assert "file_records.ticket_conversation_id IS NULL" in sql
