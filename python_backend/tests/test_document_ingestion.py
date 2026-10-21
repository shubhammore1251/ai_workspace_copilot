import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langchain_core.documents import Document
from fastapi import HTTPException

from app.api import dependencies
from app.api import files as files_api
from app.db.session import get_db
from app.main import app
from app.models.user import User
from app.models.conversation import Conversation
from app.models.file_record import FileRecord
from app.services import document_ingestion


class FakeDB:
    def __init__(self, record=None):
        self.record = record
        self.conversation = SimpleNamespace(
            id=getattr(record, "conversation_id", uuid.uuid4()),
            user_id=getattr(record, "user_id", uuid.uuid4()),
        )
        self.commit_count = 0
        self.rollback_count = 0
        self.deleted = []

    def commit(self):
        self.commit_count += 1

    def rollback(self):
        self.rollback_count += 1

    def get(self, model, record_id):
        if self.record is not None and self.record.id == record_id:
            return self.record
        return None

    def scalar(self, statement):
        entity = getattr(statement, "column_descriptions", [{}])[0].get("entity")
        params = set(statement.compile().params.values())

        if entity is Conversation:
            if (
                self.conversation.id in params
                and self.conversation.user_id in params
            ):
                return self.conversation
            return None

        if entity is FileRecord:
            record = self.record
            if record is None:
                return None
            if (
                record.id in params
                and record.user_id in params
                and record.conversation_id in params
            ):
                return record
            return None

        return None

    def delete(self, record):
        self.deleted.append(record)


@pytest.fixture(autouse=True)
def isolate_lexical_index(monkeypatch):
    monkeypatch.setattr(document_ingestion, "stage_file_chunks", lambda **kwargs: None)
    monkeypatch.setattr(document_ingestion, "activate_file_generation", lambda **kwargs: None)
    monkeypatch.setattr(document_ingestion, "discard_file_generation", lambda **kwargs: None)


class FakeVectorStore:
    def __init__(self, existing_ids=None, fail_add=False, fail_delete_ids=False):
        self.existing_ids = existing_ids or []
        self.fail_add = fail_add
        self.fail_delete_ids = fail_delete_ids
        self.added_documents = []
        self.added_ids = []
        self.deleted_calls = []
        

    def get(self, where=None, include=None):
        return {
            "ids": list(self.existing_ids),
            "metadatas": [{} for _ in self.existing_ids],
        }

    def add_documents(self, documents, ids):
        if self.fail_add:
            raise RuntimeError("Mocked vector insertion failure")
        self.added_documents.extend(documents)
        self.added_ids.extend(ids)

    def delete(self, ids=None, where=None):
        self.deleted_calls.append({"ids": ids, "where": where})

        if ids is not None and self.fail_delete_ids:
            raise RuntimeError("Mocked stale-vector deletion failure")


@pytest.fixture
def file_record():
    return SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        original_filename="sample.csv",
        storage_key="private/sample.csv",
        extension=".csv",
        content_type="text/csv",
        size_bytes=100,
        sha256="a" * 64,
        ingestion_status="pending",
        deletion_status="active",
    )


@pytest.fixture
def fake_db(file_record):
    return FakeDB(file_record)


@pytest.fixture
def api_client(fake_db):
    user = SimpleNamespace(id=fake_db.conversation.user_id, is_active=True)

    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[dependencies.get_current_user] = lambda: user
    app.dependency_overrides[dependencies.require_csrf] = lambda: object()

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


def test_ingestion_success_adds_chunks_and_completes_file(
    monkeypatch, fake_db, file_record, tmp_path
):
    store = FakeVectorStore(existing_ids=["old-chunk"])

    monkeypatch.setattr(
        document_ingestion,
        "download_file",
        lambda key, path: path.write_text("mock content", encoding="utf-8"),
    )
    monkeypatch.setattr(
        document_ingestion,
        "build_documents",
        lambda record, path: [
            Document(
                page_content="Revenue was 100",
                metadata={
                    "file_id": str(record.id),
                    "user_id": str(record.user_id),
                    "conversation_id": str(record.conversation_id),
                },
            ),
            Document(
                page_content="Costs were 40",
                metadata={
                    "file_id": str(record.id),
                    "user_id": str(record.user_id),
                    "conversation_id": str(record.conversation_id),
                },
            ),
        ],
    )
    monkeypatch.setattr(
        document_ingestion, "get_vector_store", lambda: store
    )

    count = document_ingestion.ingest_file(fake_db, file_record)

    assert count == 2
    assert file_record.ingestion_status == "completed"
    assert len(store.added_documents) == 2
    assert len(store.added_ids) == 2
    assert all(
        doc.metadata["index_version"]
        for doc in store.added_documents
    )
    assert store.deleted_calls == [{"ids": ["old-chunk"], "where": None}]


def test_ingestion_failure_preserves_previous_chunks(
    monkeypatch, fake_db, file_record
):
    store = FakeVectorStore(
        existing_ids=["old-chunk"],
        fail_add=True,
    )

    monkeypatch.setattr(
        document_ingestion,
        "download_file",
        lambda key, path: path.write_text("mock content", encoding="utf-8"),
    )
    monkeypatch.setattr(
        document_ingestion,
        "build_documents",
        lambda record, path: [
            Document(
                page_content="New content",
                metadata={"file_id": str(record.id), "user_id": str(record.user_id), "conversation_id": str(record.conversation_id)},
            )
        ],
    )
    monkeypatch.setattr(
        document_ingestion, "get_vector_store", lambda: store
    )

    with pytest.raises(RuntimeError, match="Mocked vector insertion failure"):
        document_ingestion.ingest_file(fake_db, file_record)

    assert file_record.ingestion_status == "failed"
    assert "old-chunk" not in [
        item_id
        for call in store.deleted_calls
        for item_id in (call["ids"] or [])
    ]
    assert len(store.deleted_calls) == 1
    assert store.deleted_calls[0]["where"] is None
    assert store.deleted_calls[0]["ids"]


def test_ingestion_endpoint_rejects_file_not_owned_by_user(
    api_client, fake_db, monkeypatch
):
    fake_db.record = None

    response = api_client.post(
        f"/api/v1/files/{uuid.uuid4()}/ingest?conversation_id={fake_db.conversation.id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "File not found"



def test_file_endpoint_rejects_a_different_conversation(api_client, fake_db):
    other_conversation_id = uuid.uuid4()
    response = api_client.get(
        f"/api/v1/files/{fake_db.record.id}?conversation_id={other_conversation_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


def test_ingestion_endpoint_rejects_unsupported_file_type(
    api_client, fake_db, monkeypatch
):
    fake_db.record.extension = ".doc"

    def unexpected_ingestion(*args, **kwargs):
        pytest.fail("Ingestion must not run for unsupported file types")

    monkeypatch.setattr(files_api, "ingest_file", unexpected_ingestion)

    response = api_client.post(
        f"/api/v1/files/{fake_db.record.id}/ingest?conversation_id={fake_db.conversation.id}"
    )

    assert response.status_code == 415
    assert response.json()["detail"] == (
        "This file type is not supported for ingestion"
    )


def test_delete_endpoint_does_not_delete_b2_if_vector_cleanup_fails(
    api_client, fake_db, monkeypatch
):
    b2_calls = []

    def fail_vector_cleanup(file_id):
        raise RuntimeError("Mocked Chroma failure")

    monkeypatch.setattr(
        files_api, "delete_file_vectors", fail_vector_cleanup
    )
    monkeypatch.setattr(
        files_api,
        "b2_delete_file",
        lambda key: b2_calls.append(key),
    )

    response = api_client.delete(
        f"/api/v1/files/{fake_db.record.id}?conversation_id={fake_db.conversation.id}"
    )
     
    assert response.status_code == 502
    assert b2_calls == []
    assert fake_db.deleted == []
    assert fake_db.record.deletion_status == "pending"
    assert fake_db.commit_count == 1


def test_stale_vector_cleanup_failure_keeps_new_index(
    monkeypatch, fake_db, file_record
):
    store = FakeVectorStore(
        existing_ids=["old-chunk"],
        fail_delete_ids=True,
    )

    monkeypatch.setattr(
        document_ingestion,
        "download_file",
        lambda key, path: path.write_text(
            "mock content", encoding="utf-8"
        ),
    )
    monkeypatch.setattr(
        document_ingestion,
        "build_documents",
        lambda record, path: [
            Document(
                page_content="Replacement content",
                metadata={"file_id": str(record.id), "user_id": str(record.user_id), "conversation_id": str(record.conversation_id)},
            )
        ],
    )
    monkeypatch.setattr(
        document_ingestion, "get_vector_store", lambda: store
    )

    count = document_ingestion.ingest_file(fake_db, file_record)

    assert count == 1
    assert file_record.ingestion_status == "completed"
    assert len(store.added_ids) == 1
    assert store.deleted_calls == [
        {"ids": ["old-chunk"], "where": None}
    ]



def test_delete_endpoint_success_cleans_up_in_order(
    api_client, fake_db, monkeypatch
):
    operations = []

    monkeypatch.setattr(
        files_api,
        "delete_file_vectors",
        lambda file_id: operations.append("vectors"),
    )
    monkeypatch.setattr(
        files_api,
        "b2_delete_file",
        lambda key: operations.append("b2"),
    )

    original_delete = fake_db.delete
    original_commit = fake_db.commit

    def tracked_delete(record):
        operations.append("database_delete")
        original_delete(record)

    def tracked_commit():
        operations.append("database_commit")
        original_commit()

    monkeypatch.setattr(fake_db, "delete", tracked_delete)
    monkeypatch.setattr(fake_db, "commit", tracked_commit)

    response = api_client.delete(
        f"/api/v1/files/{fake_db.record.id}?conversation_id={fake_db.conversation.id}"
    )

    assert response.status_code == 200
    assert response.json()["message"] == "File deleted successfully"
    assert operations == [
        "database_commit",  # persist pending status
        "vectors",
        "b2",
        "database_delete",
        "database_commit",  # commit final record deletion
    ]
    assert fake_db.deleted == [fake_db.record]



def test_delete_endpoint_retains_database_record_if_b2_fails(
    api_client, fake_db, monkeypatch
):
    vector_calls = []

    monkeypatch.setattr(
        files_api,
        "delete_file_vectors",
        lambda file_id: vector_calls.append(file_id),
    )

    def fail_b2_delete(key):
        raise RuntimeError("Mocked B2 deletion failure")

    monkeypatch.setattr(
        files_api, "b2_delete_file", fail_b2_delete
    )

    response = api_client.delete(
        f"/api/v1/files/{fake_db.record.id}?conversation_id={fake_db.conversation.id}"
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "File could not be deleted from storage; retry deletion"
    )
    assert vector_calls == [fake_db.record.id]
    assert fake_db.record.deletion_status == "pending"
    assert fake_db.commit_count == 1
    assert fake_db.deleted == []



def test_delete_endpoint_retries_pending_deletion(
    api_client, fake_db, monkeypatch
):
    fake_db.record.deletion_status = "pending"
    operations = []

    monkeypatch.setattr(
        files_api,
        "delete_file_vectors",
        lambda file_id: operations.append("vectors"),
    )
    monkeypatch.setattr(
        files_api,
        "b2_delete_file",
        lambda key: operations.append("b2"),
    )

    response = api_client.delete(
        f"/api/v1/files/{fake_db.record.id}?conversation_id={fake_db.conversation.id}"
    )

    assert response.status_code == 200
    assert operations == ["vectors", "b2"]
    assert fake_db.deleted == [fake_db.record]
    # Already-pending records do not need another initial commit.
    assert fake_db.commit_count == 1


def test_file_list_excludes_pending_deletion_files(
    api_client, fake_db, monkeypatch
):
    fake_db.record.deletion_status = "pending"
    captured = {}

    class FakeScalarResult:
        def all(self):
            return []

    def fake_scalars(statement):
        captured["statement"] = statement
        return FakeScalarResult()

    monkeypatch.setattr(
        fake_db, "scalars", fake_scalars, raising=False
    )

    response = api_client.get(f"/api/v1/files?conversation_id={fake_db.conversation.id}")

    assert response.status_code == 200
    assert response.json() == []

    sql = str(
        captured["statement"].compile(
            compile_kwargs={"literal_binds": True}
        )
    )
    assert "deletion_status" in sql
    assert "'active'" in sql


@pytest.mark.parametrize(
    ("method", "path_suffix"),
    [
        ("get", ""),
        ("get", "/download"),
        ("post", "/ingest"),
    ],
)
def test_pending_deletion_file_rejects_access(
    api_client, fake_db, method, path_suffix
):
    fake_db.record.deletion_status = "pending"

    response = getattr(api_client, method)(
        f"/api/v1/files/{fake_db.record.id}{path_suffix}?conversation_id={fake_db.conversation.id}"
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "File deletion is pending; this operation is unavailable"
    )


def test_delete_endpoint_handles_initial_database_commit_failure(
    api_client, fake_db, monkeypatch
):
    cleanup_calls = []

    def fail_commit():
        raise RuntimeError("Mocked database commit failure")

    monkeypatch.setattr(fake_db, "commit", fail_commit)
    monkeypatch.setattr(
        files_api,
        "delete_file_vectors",
        lambda file_id: cleanup_calls.append("vectors"),
    )
    monkeypatch.setattr(
        files_api,
        "b2_delete_file",
        lambda key: cleanup_calls.append("b2"),
    )

    response = api_client.delete(
        f"/api/v1/files/{fake_db.record.id}?conversation_id={fake_db.conversation.id}"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not start file deletion"
    assert fake_db.rollback_count == 1
    assert fake_db.record.deletion_status == "pending"
    assert fake_db.deleted == []
    assert cleanup_calls == []

def test_docx_ingestion_extracts_paragraphs_and_native_tables(tmp_path):
    pytest.importorskip("docx")
    from docx import Document
    from app.services.document_ingestion import extract_sections

    path = tmp_path / "report.docx"
    document = Document()
    document.add_paragraph("Quarterly performance")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Product"
    table.cell(0, 1).text = "Sales"
    table.cell(1, 0).text = "A"
    table.cell(1, 1).text = "100"
    document.save(path)

    sections = extract_sections(path, ".docx")
    assert any(section["text"] == "Quarterly performance" for section in sections)
    assert any("Product | Sales" in section["text"] and "A | 100" in section["text"] for section in sections)