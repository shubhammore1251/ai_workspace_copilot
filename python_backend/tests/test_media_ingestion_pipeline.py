
import uuid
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


def test_audio_ingestion_extracts_transcript_then_indexes_it(
    monkeypatch, tmp_path
):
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
    )

    db = FakeDB(record)
    store = FakeVectorStore()
    extraction_events = []

    def download(_key, destination):
        from pathlib import Path

        Path(destination).write_bytes(b"fake audio")

    monkeypatch.setattr(document_ingestion, "download_file", download)
    monkeypatch.setattr(
        document_ingestion,
        "extract_media_content",
        lambda path, extension, file_record=None: (
            "Revenue increased by 12 percent.",
            "audio_transcription",
            "test-transcriber",
        ),
    )
    monkeypatch.setattr(
        document_ingestion,
        "save_extraction",
        lambda db, file_record, **kwargs: extraction_events.append(kwargs),
    )
    monkeypatch.setattr(
        document_ingestion, "get_vector_store", lambda **kwargs: store
    )
    monkeypatch.setattr(
        document_ingestion, "stage_file_chunks", lambda **kwargs: None
    )
    monkeypatch.setattr(
        document_ingestion, "activate_file_generation", lambda **kwargs: None
    )
    monkeypatch.setattr(
        document_ingestion, "discard_file_generation", lambda **kwargs: None
    )

    count = document_ingestion.ingest_file(db, record)

    assert count >= 1
    assert record.ingestion_status == "completed"
    assert any(
        "Revenue increased by 12 percent" in doc.page_content
        for doc in store.documents
    )
    assert [event["status"] for event in extraction_events] == [
        "processing",
        "completed",
    ]
    assert (
        extraction_events[-1]["extracted_text"]
        == "Revenue increased by 12 percent."
    )
