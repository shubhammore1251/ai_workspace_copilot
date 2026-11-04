import uuid

import pytest
from langchain_core.documents import Document

from app.services.retrieval.base import RetrievalHit

from app.services import retrieval_service


class FakeScalars:
    def all(self):
        return []


class FakeDB:
    def scalars(self, statement):
        return FakeScalars()


def test_retrieve_returns_empty_without_eligible_files():
    result = retrieval_service.retrieve(FakeDB(), uuid.uuid4(), "question", uuid.uuid4())
    assert result["results"] == []
    assert result["context"] == ""
    assert result["retrieval"] == ["vector", "bm25", "rrf", "reranking"]


def test_retrieve_rejects_empty_query():
    with pytest.raises(ValueError, match="Query must not be empty"):
        retrieval_service.retrieve(FakeDB(), uuid.uuid4(), "  ", uuid.uuid4())


def test_retrieve_rejects_nonpositive_limits():
    with pytest.raises(ValueError, match="limits must be positive"):
        retrieval_service.retrieve(
            FakeDB(), uuid.uuid4(), "question", uuid.uuid4(), candidate_k=0
        )


def test_workspace_summary_loads_chunks_across_all_eligible_files(monkeypatch):
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    file_ids = [str(uuid.uuid4()), str(uuid.uuid4())]
    docs = [
        Document(
            page_content=f"Important section from file {index}",
            metadata={
                "user_id": str(user_id),
                "conversation_id": "__workspace__",
                "scope": "workspace",
                "file_id": file_id,
                "filename": f"document-{index}.pdf",
                "source": f"page {index}",
                "page": index,
                "chunk_index": 0,
            },
        )
        for index, file_id in enumerate(file_ids, start=1)
    ]

    monkeypatch.setattr(
        retrieval_service,
        "eligible_file_ids",
        lambda db, uid, cid, *, scope="both": (
            file_ids if scope == "workspace" else []
        ),
    )
    monkeypatch.setattr(
        retrieval_service,
        "retrieve_all_file_chunks",
        lambda **kwargs: [
            RetrievalHit(document=doc, score=1.0, source_method="indexed_document_chunks")
            for doc in docs
        ],
    )
    monkeypatch.setattr(
        retrieval_service,
        "get_vector_store",
        lambda: (_ for _ in ()).throw(AssertionError("summary should not use top-k search")),
    )

    result = retrieval_service.retrieve(
        FakeDB(),
        user_id,
        "Search my uploaded documents and summarize the key points, citing the relevant sources.",
        conversation_id,
    )

    assert result["summary_mode"] is True
    assert result["retrieval_scope"] == "workspace"
    assert result["summary_file_count"] == 2
    assert result["summary_chunk_count"] == 2
    assert "Important section from file 1" in result["context"]
    assert "Important section from file 2" in result["context"]
    assert {source["filename"] for source in result["sources"]} == {
        "document-1.pdf",
        "document-2.pdf",
    }


def test_regular_question_keeps_existing_semantic_retrieval_path(monkeypatch):
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    calls = []

    def fake_eligible(db, uid, cid, *, scope="both"):
        calls.append(scope)
        return []

    monkeypatch.setattr(retrieval_service, "eligible_file_ids", fake_eligible)
    result = retrieval_service.retrieve(
        FakeDB(), user_id, "Where is authentication implemented?", conversation_id
    )

    assert result["results"] == []
    assert result["summary_mode"] is False
    assert calls == ["workspace", "conversation"]



def test_explicit_attachment_retrieval_ignores_workspace_documents(monkeypatch):
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    attached_file_id = str(uuid.uuid4())

    class AttachmentScalars:
        def all(self):
            return [attached_file_id]

    class AttachmentDB:
        def scalars(self, statement):
            return AttachmentScalars()

    attachment_doc = Document(
        page_content="CI/CD pipelines automate build, test, and deployment stages.",
        metadata={
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "scope": "conversation",
            "file_id": attached_file_id,
            "filename": "CI_CD_Learning_Notes.pdf",
            "source": "page 1",
            "chunk_index": 0,
        },
    )

    monkeypatch.setattr(retrieval_service, "eligible_file_ids", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        retrieval_service,
        "retrieve_all_file_chunks",
        lambda **kwargs: [
            RetrievalHit(
                document=attachment_doc,
                score=1.0,
                source_method="indexed_document_chunks",
            )
        ],
    )
    monkeypatch.setattr(
        retrieval_service,
        "get_vector_store",
        lambda: (_ for _ in ()).throw(
            AssertionError("full attachment summary should use indexed chunks")
        ),
    )

    result = retrieval_service.retrieve(
        AttachmentDB(),
        user_id,
        "What is this document talking about?",
        conversation_id,
        attachment_file_ids=[attached_file_id],
    )

    assert result["retrieval_scope"] == "attachment"
    assert result["attachment_file_ids"] == [attached_file_id]
    assert result["results"]
    assert all(
        item["metadata"]["file_id"] == attached_file_id
        for item in result["results"]
    )
    assert "CI/CD pipelines" in result["context"]
