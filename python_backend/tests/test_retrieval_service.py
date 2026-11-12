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
    result = retrieval_service.retrieve(
        FakeDB(), uuid.uuid4(), "question", uuid.uuid4()
    )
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
        lambda db, uid, cid, *, scope="both", ticket_id=None: (
            file_ids if scope == "workspace" else []
        ),
    )
    monkeypatch.setattr(
        retrieval_service,
        "retrieve_all_file_chunks",
        lambda **kwargs: [
            RetrievalHit(
                document=doc, score=1.0, source_method="indexed_document_chunks"
            )
            for doc in docs
        ],
    )
    monkeypatch.setattr(
        retrieval_service,
        "get_vector_store",
        lambda: (_ for _ in ()).throw(
            AssertionError("summary should not use top-k search")
        ),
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

    def fake_eligible(db, uid, cid, *, scope="both", ticket_id=None):
        calls.append(scope)
        return []

    monkeypatch.setattr(retrieval_service, "eligible_file_ids", fake_eligible)
    result = retrieval_service.retrieve(
        FakeDB(), user_id, "Where is authentication implemented?", conversation_id
    )

    assert result["results"] == []
    assert result["summary_mode"] is False
    assert calls == ["workspace", "conversation"]


def test_explicit_attachment_analysis_loads_all_chunks_for_only_selected_file(
    monkeypatch,
):
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    selected_file_id = str(uuid.uuid4())
    unrelated_file_id = str(uuid.uuid4())
    docs = [
        Document(
            page_content="Refund policy from the selected attachment.",
            metadata={
                "user_id": str(user_id),
                "conversation_id": str(conversation_id),
                "scope": "ticket",
                "file_id": selected_file_id,
                "filename": "CraveKart_Policy.docx",
                "chunk_index": 0,
            },
        )
    ]

    class AttachmentDB:
        def scalars(self, statement):
            class Values:
                def all(self):
                    return [uuid.UUID(selected_file_id)]

            return Values()

    monkeypatch.setattr(
        retrieval_service,
        "retrieve_all_file_chunks",
        lambda **kwargs: (
            [
                RetrievalHit(
                    document=doc, score=1.0, source_method="indexed_document_chunks"
                )
                for doc in docs
            ]
            if kwargs["eligible_file_ids"] == [selected_file_id]
            else []
        ),
    )
    monkeypatch.setattr(
        retrieval_service,
        "eligible_file_ids",
        lambda db, uid, cid, *, scope="both", ticket_id=None: (
            [unrelated_file_id] if scope == "workspace" else []
        ),
    )
    monkeypatch.setattr(
        retrieval_service,
        "get_vector_store",
        lambda: (_ for _ in ()).throw(
            AssertionError("attachment analysis must load all selected-file chunks")
        ),
    )

    result = retrieval_service.retrieve(
        AttachmentDB(),
        user_id,
        "Analyze the attached file and explain its relevance to this ticket.",
        conversation_id,
        attachment_file_ids=[selected_file_id],
        ticket_id=uuid.uuid4(),
    )

    assert result["retrieval_scope"] == "attachment"
    assert result["summary_mode"] is True
    assert result["attachment_file_ids"] == [selected_file_id]
    assert "selected attachment" in result["context"]
    assert unrelated_file_id not in result["attachment_file_ids"]


def test_complete_table_extraction_loads_all_selected_attachment_chunks(monkeypatch):
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    selected_file_id = str(uuid.uuid4())
    calls = []

    class AttachmentDB:
        def scalars(self, statement):
            class Values:
                def all(self):
                    return [uuid.UUID(selected_file_id)]

            return Values()

    def load_all(**kwargs):
        calls.append(kwargs)
        return [
            RetrievalHit(
                document=Document(
                    page_content=f"Table row {index}: ND-{1040 + index} | 31 | 22 | 71%",
                    metadata={
                        "user_id": str(user_id),
                        "conversation_id": str(conversation_id),
                        "file_id": selected_file_id,
                        "filename": "Nimbusdesk_Knowledge_Base.pdf",
                        "page": 2,
                        "chunk_index": index,
                    },
                ),
                score=1.0,
                source_method="indexed_document_chunks",
            )
            for index in range(3)
        ]

    monkeypatch.setattr(retrieval_service, "retrieve_all_file_chunks", load_all)
    monkeypatch.setattr(
        retrieval_service,
        "get_vector_store",
        lambda: (_ for _ in ()).throw(
            AssertionError("complete table extraction must not use top-k retrieval")
        ),
    )

    result = retrieval_service.retrieve(
        AttachmentDB(),
        user_id,
        "Extract the complete weekly ticket analysis table from the attached PDF.",
        conversation_id,
        attachment_file_ids=[selected_file_id],
        ticket_id=uuid.uuid4(),
    )

    assert result["summary_mode"] is True
    assert len(calls) == 1
    assert calls[0]["eligible_file_ids"] == [selected_file_id]
    assert (
        result["retrieval_diagnostics"]["attachment"]["mode"]
        == "all_selected_file_chunks"
    )
    assert "Table row 2" in result["context"]


def test_document_key_findings_followup_loads_all_selected_attachment_chunks(monkeypatch):
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    selected_file_id = str(uuid.uuid4())

    class AttachmentDB:
        def scalars(self, statement):
            class Values:
                def all(self):
                    return [uuid.UUID(selected_file_id)]

            return Values()

    monkeypatch.setattr(
        retrieval_service,
        "retrieve_all_file_chunks",
        lambda **kwargs: [
            RetrievalHit(
                document=Document(
                    page_content="Page 2 table: ND-1042 | 31 | 22 | 71%",
                    metadata={
                        "user_id": str(user_id),
                        "conversation_id": str(conversation_id),
                        "file_id": selected_file_id,
                        "filename": "Nimbusdesk_Knowledge_Base.pdf",
                        "page": 2,
                        "chunk_index": 1,
                    },
                ),
                score=1.0,
                source_method="indexed_document_chunks",
            )
        ],
    )
    monkeypatch.setattr(
        retrieval_service,
        "get_vector_store",
        lambda: (_ for _ in ()).throw(
            AssertionError("document follow-up must load all selected-file chunks")
        ),
    )

    result = retrieval_service.retrieve(
        AttachmentDB(),
        user_id,
        "Explain the key findings from this document in simple English.",
        conversation_id,
        attachment_file_ids=[selected_file_id],
        ticket_id=uuid.uuid4(),
    )

    assert result["summary_mode"] is True
    assert result["retrieval_diagnostics"]["attachment"]["mode"] == "all_selected_file_chunks"
    assert "ND-1042" in result["context"]
