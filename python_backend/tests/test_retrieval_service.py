import uuid

import pytest
from langchain_core.documents import Document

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