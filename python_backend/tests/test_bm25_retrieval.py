from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from langchain_core.documents import Document

from app.services.retrieval import bm25


def _point(point_id="chunk-1", *, user_id="u1", file_id="f1", conversation_id="c1"):
    return SimpleNamespace(
        id=point_id,
        score=2.5,
        payload={
            "page_content": "Refund the customer for a missing item.",
            "bm25_active": True,
            "metadata": {
                "user_id": user_id,
                "file_id": file_id,
                "conversation_id": conversation_id,
                "chunk_index": 0,
            },
        },
    )


def test_stage_file_chunks_validates_scope_and_marks_points_inactive(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)
    document = Document(
        page_content="Refund policy",
        metadata={
            "file_id": "f1",
            "user_id": "u1",
            "conversation_id": "c1",
            "index_version": "g1",
        },
    )

    bm25.stage_file_chunks(
        file_id="f1",
        user_id="u1",
        generation="g1",
        documents=[document],
        chunk_ids=["chunk-1"],
    )

    client.set_payload.assert_called_once()
    kwargs = client.set_payload.call_args.kwargs
    assert kwargs["payload"] == {"bm25_active": False}
    assert kwargs["points"].points == ["chunk-1"]


def test_stage_file_chunks_rejects_cross_user_metadata(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)
    document = Document(
        page_content="Private",
        metadata={
            "file_id": "f1",
            "user_id": "another-user",
            "conversation_id": "c1",
            "index_version": "g1",
        },
    )

    with pytest.raises(ValueError):
        bm25.stage_file_chunks(
            file_id="f1",
            user_id="u1",
            generation="g1",
            documents=[document],
            chunk_ids=["chunk-1"],
        )
    client.set_payload.assert_not_called()


def test_activate_file_generation_activates_only_requested_generation(monkeypatch):
    client = MagicMock()
    client.count.return_value = SimpleNamespace(count=2)
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)

    bm25.activate_file_generation(
        file_id="f1",
        user_id="u1",
        generation="g2",
    )

    assert client.set_payload.call_count == 2
    assert client.set_payload.call_args_list[0].kwargs["payload"] == {
        "bm25_active": False
    }
    assert client.set_payload.call_args_list[1].kwargs["payload"] == {
        "bm25_active": True
    }


def test_activate_file_generation_fails_without_staged_points(monkeypatch):
    client = MagicMock()
    client.count.return_value = SimpleNamespace(count=0)
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)

    with pytest.raises(RuntimeError):
        bm25.activate_file_generation(
            file_id="f1",
            user_id="u1",
            generation="missing",
        )
    client.set_payload.assert_not_called()


def test_retrieve_bm25_uses_authorized_scope_and_maps_hits(monkeypatch):
    client = MagicMock()
    client.query_points.return_value = SimpleNamespace(points=[_point()])
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)

    hits = bm25.retrieve_bm25(
        None,
        "missing item refund",
        "u1",
        "c1",
        ["f1"],
        k=5,
    )

    assert len(hits) == 1
    assert hits[0].document.page_content == "Refund the customer for a missing item."
    assert hits[0].document.metadata["user_id"] == "u1"
    assert hits[0].source_method == "bm25"
    kwargs = client.query_points.call_args.kwargs
    assert kwargs["using"] == "page_content"
    assert kwargs["limit"] == 5
    assert kwargs["query_filter"] is not None


def test_retrieve_bm25_returns_empty_without_eligible_files(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)

    assert bm25.retrieve_bm25(None, "refund", "u1", "c1", [], k=5) == []
    client.query_points.assert_not_called()


def test_delete_file_bm25_deletes_only_matching_file(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)

    bm25.delete_file_bm25("f1")

    client.delete.assert_called_once()
    assert client.delete.call_args.kwargs["wait"] is True
    assert client.delete.call_args.kwargs["points_selector"] is not None


def test_retrieve_all_file_chunks_is_scoped_and_paginates(monkeypatch):
    client = MagicMock()
    client.scroll.side_effect = [
        ([_point()], None),
    ]
    monkeypatch.setattr(bm25, "get_qdrant_client", lambda: client)

    hits = bm25.retrieve_all_file_chunks(
        user_id="u1",
        eligible_file_ids=["f1"],
        conversation_id="c1",
    )

    assert len(hits) == 1
    assert hits[0].source_method == "indexed_document_chunks"
    assert client.scroll.call_args.kwargs["with_payload"] is True
