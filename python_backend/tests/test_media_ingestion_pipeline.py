import uuid
import pytest
from types import SimpleNamespace

from app.models.conversation import Conversation
from app.models.file_record import FileRecord
from app.services import document_ingestion


class FakeDB:
    def __init__(self, record):
        self.record = record
        self.commits = 0
        self.rollbacks = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def get(self, model, record_id):
        if record_id == self.record.id and model is FileRecord:
            return self.record
        return None

    def scalar(self, statement):
        entity = statement.column_descriptions[0]["entity"]

        if entity is Conversation:
            return SimpleNamespace(
                id=self.record.conversation_id,
                user_id=self.record.user_id,
            )

        if entity is FileRecord:
            return self.record

        return None


class FakeVectorStore:
    def __init__(self):
        self.documents = []
        self.ids = []

    def get(self, where=None, include=None):
        return {"ids": [], "metadatas": []}

    def add_documents(self, documents, ids):
        self.documents.extend(documents)
        self.ids.extend(ids)

    def delete(self, ids=None, where=None):
        return None


def test_audio_ingestion_is_rejected(monkeypatch):
    record = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        ticket_id=None,
        ticket_conversation_id=None,
        storage_key="private/audio.wav",
        extension=".wav",
        original_filename="meeting.wav",
        ingestion_status="pending",
        deletion_status="active",
        file_role="upload",
    )
    db = FakeDB(record)
    with pytest.raises(ValueError, match="no longer supported"):
        document_ingestion.ingest_file(db, record)
