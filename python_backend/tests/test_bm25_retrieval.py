from langchain_core.documents import Document

from app.services.retrieval.bm25 import (
    activate_file_generation,
    delete_file_bm25,
    retrieve_bm25,
    stage_file_chunks,
    tokenize,
)


def _index_file(db_path, file_id, user_id, contents, generation="g1", conversation_id="c1"):
    documents = [
        Document(
            page_content=content,
            metadata={
                "user_id": user_id,
                "file_id": file_id,
                "filename": f"{file_id}.txt",
                "conversation_id": conversation_id,
                "chunk_index": index,
            },
        )
        for index, content in enumerate(contents)
    ]
    ids = [f"{file_id}-{generation}-{index}" for index in range(len(documents))]

    stage_file_chunks(
        file_id=file_id,
        user_id=user_id,
        generation=generation,
        documents=documents,
        chunk_ids=ids,
        db_path=db_path,
    )
    activate_file_generation(
        file_id=file_id,
        user_id=user_id,
        generation=generation,
        db_path=db_path,
    )


def test_bm25_ranks_technical_terms_and_filters_users(tmp_path):
    db_path = tmp_path / "bm25.sqlite3"
    _index_file(
        db_path,
        "f1",
        "u1",
        [
            "The application uses PostgreSQL for durable records",
            "A general overview of workspace productivity",
        ],
    )
    _index_file(
        db_path,
        "f2",
        "u1",
        ["PostgreSQL indexes improve query performance"],
    )
    _index_file(
        db_path,
        "f3",
        "u2",
        ["PostgreSQL indexes and secret unrelated user content"],
    )
    _index_file(
        db_path,
        "f4",
        "u1",
        ["PostgreSQL indexes from a different conversation"],
        conversation_id="c2",
    )

    hits = retrieve_bm25(
        None, "PostgreSQL indexes", "u1", "c1", ["f1", "f2", "f3", "f4"],
        k=5, db_path=db_path,
    )

    assert hits
    assert "PostgreSQL indexes" in hits[0].document.page_content
    assert all(hit.document.metadata["user_id"] == "u1" for hit in hits)
    assert all(hit.document.metadata["file_id"] != "f3" for hit in hits)
    assert all(hit.document.metadata["conversation_id"] == "c1" for hit in hits)
    assert all(hit.document.metadata["file_id"] != "f4" for hit in hits)


def test_tokenize_preserves_technical_tokens():
    assert "c++" in tokenize("C++ and python_3 text-embedding-3-small")


def test_empty_query_or_file_list_returns_no_hits(tmp_path):
    _index_file(tmp_path / "bm25.sqlite3", "f1", "u1", ["Some searchable text"])

    assert retrieve_bm25(
        None, "  ", "u1", "c1", ["f1"], db_path=tmp_path / "bm25.sqlite3"
    ) == []
    assert retrieve_bm25(
        None, "searchable", "u1", "c1", [], db_path=tmp_path / "bm25.sqlite3"
    ) == []


def test_bm25_index_persists_between_connections(tmp_path):
    db_path = tmp_path / "bm25.sqlite3"
    _index_file(db_path, "f1", "u1", ["LangGraph orchestrates agent workflows"])

    hits = retrieve_bm25(
        None, "LangGraph workflows", "u1", "c1", ["f1"], db_path=db_path
    )

    assert hits
    assert hits[0].document.metadata["file_id"] == "f1"


def test_reingestion_replaces_old_generation(tmp_path):
    db_path = tmp_path / "bm25.sqlite3"
    _index_file(db_path, "f1", "u1", ["Legacy indexing implementation"])

    _index_file(
        db_path, "f1", "u1",
        ["New SQLite BM25 indexing implementation"],
        generation="g2",
    )

    new_hits = retrieve_bm25(
        None, "SQLite BM25", "u1", "c1", ["f1"], db_path=db_path
    )
    old_hits = retrieve_bm25(
        None, "Legacy", "u1", "c1", ["f1"], db_path=db_path
    )

    assert new_hits
    assert old_hits == []


def test_staged_generation_is_not_searchable_until_activated(tmp_path):
    db_path = tmp_path / "bm25.sqlite3"
    _index_file(db_path, "f1", "u1", ["Existing searchable generation"])

    documents = [
        Document(
            page_content="Replacement generation has a unique keyword",
            metadata={"user_id": "u1", "file_id": "f1", "conversation_id": "c1", "chunk_index": 0},
        )
    ]
    stage_file_chunks(
        file_id="f1",
        user_id="u1",
        generation="g2",
        documents=documents,
        chunk_ids=["f1-g2-0"],
        db_path=db_path,
    )

    assert retrieve_bm25(
        None, "unique keyword", "u1", "c1", ["f1"], db_path=db_path
    ) == []

    previous_hits = retrieve_bm25(
        None, "Existing searchable", "u1", "c1", ["f1"], db_path=db_path
    )
    assert previous_hits


def test_delete_file_removes_all_lexical_chunks(tmp_path):
    db_path = tmp_path / "bm25.sqlite3"
    _index_file(db_path, "f1", "u1", ["Persistent indexed content"])

    delete_file_bm25("f1", db_path=db_path)

    assert retrieve_bm25(
        None, "Persistent indexed", "u1", "c1", ["f1"], db_path=db_path
    ) == []