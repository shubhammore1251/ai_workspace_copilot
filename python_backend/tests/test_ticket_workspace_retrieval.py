import uuid

from app.services import retrieval_service


class FakeScalars:
    def __init__(self, values):
        self.values = values

    def all(self):
        return self.values


class FakeDB:
    def __init__(self, file_ids):
        self.file_ids = file_ids
        self.statements = []

    def scalars(self, statement):
        self.statements.append(statement)
        return FakeScalars(self.file_ids)


def test_workspace_retrieval_is_owner_scoped_and_does_not_require_conversation(monkeypatch):
    user_id = uuid.uuid4()
    db = FakeDB(["file-1"])
    calls = {}

    monkeypatch.setattr(retrieval_service, "get_vector_store", lambda: object())

    def vector(store, query, owner_id, scope_id, file_ids, k):
        calls["vector_scope"] = scope_id
        calls["vector_files"] = file_ids
        return []

    def bm25(store, query, owner_id, scope_id, file_ids, k):
        calls["bm25_scope"] = scope_id
        calls["bm25_files"] = file_ids
        return []

    monkeypatch.setattr(retrieval_service, "retrieve_vector", vector)
    monkeypatch.setattr(retrieval_service, "retrieve_bm25", bm25)
    monkeypatch.setattr(retrieval_service, "retrieve_hybrid", lambda *args, **kwargs: [])
    monkeypatch.setattr(retrieval_service, "rerank_hits", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        retrieval_service,
        "assemble_context",
        lambda hits, max_chars: {"context": "", "sources": []},
    )

    result = retrieval_service.retrieve_workspace(db, user_id, "refund policy")

    assert calls["vector_scope"] == "__workspace__"
    assert calls["bm25_scope"] == "__workspace__"
    assert calls["vector_files"] == ["file-1"]
    assert calls["bm25_files"] == ["file-1"]
    assert result["retrieval_scope"] == "workspace"
    assert result["workspace_file_count"] == 1
    sql = str(db.statements[0])
    assert "conversation_id IS NULL" in sql
    assert "user_id" in sql


def test_workspace_retrieval_returns_empty_diagnostics_when_no_indexed_files():
    result = retrieval_service.retrieve_workspace(
        FakeDB([]), uuid.uuid4(), "refund policy"
    )

    assert result["results"] == []
    assert result["context"] == ""
    assert result["retrieval_scope"] == "workspace"
    assert result["workspace_file_count"] == 0
    assert result["retrieval_diagnostics"]["workspace"]["eligible_file_count"] == 0
