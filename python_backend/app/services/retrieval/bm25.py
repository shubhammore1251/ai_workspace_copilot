from __future__ import annotations

import json
import logging
import re
import sqlite3
from contextlib import contextmanager
from collections.abc import Iterator
from pathlib import Path
from typing import Iterable

from langchain_core.documents import Document

from app.core.config import settings
from app.services.retrieval.base import RetrievalHit
from app.services.retrieval.qdrant_store import QdrantVectorStore

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9_+#.-]+", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    """Tokenize text while retaining common technical identifiers."""
    return [token.lower() for token in _TOKEN_RE.findall(text or "")]


def get_bm25_db_path() -> Path:
    """Keep the persistent lexical index in its own data directory."""
    return Path(settings.bm25_persist_directory) / "awc_bm25.sqlite3"


@contextmanager
def _connect(
    db_path: str | Path | None = None,
) -> Iterator[sqlite3.Connection]:
    path = Path(db_path) if db_path is not None else get_bm25_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row

    try:
        # FTS5 stores searchable text and filterable metadata together.
        connection.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS bm25_chunks USING fts5(
                chunk_id UNINDEXED,
                file_id UNINDEXED,
                user_id UNINDEXED,
                generation UNINDEXED,
                active UNINDEXED,
                metadata_json UNINDEXED,
                content,
                tokenize='unicode61'
            )
            """
        )
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def stage_file_chunks(
    *,
    file_id: str,
    user_id: str,
    generation: str,
    documents: list[Document],
    chunk_ids: list[str],
    db_path: str | Path | None = None,
) -> None:
    """Persist a replacement generation without making it searchable yet."""

    if len(documents) != len(chunk_ids):
        raise ValueError("Each BM25 document must have a matching chunk ID")

    # Validate document ownership and conversation metadata before staging.
    for document in documents:
        metadata = document.metadata

        if (
            str(metadata.get("file_id")) != file_id
            or str(metadata.get("user_id")) != user_id
            or not metadata.get("conversation_id")
        ):
            raise ValueError(
                "BM25 document metadata does not match the expected "
                "file, user, or conversation scope."
            )

    with _connect(db_path) as connection:
        connection.execute(
            """
            DELETE FROM bm25_chunks
            WHERE file_id = ? AND user_id = ? AND generation = ?
            """,
            (file_id, user_id, generation),
        )

        connection.executemany(
            """
            INSERT INTO bm25_chunks
                (chunk_id, file_id, user_id, generation, active,
                 metadata_json, content)
            VALUES (?, ?, ?, ?, 0, ?, ?)
            """,
            [
                (
                    chunk_id,
                    file_id,
                    user_id,
                    generation,
                    json.dumps(document.metadata, ensure_ascii=False),
                    document.page_content,
                )
                for document, chunk_id in zip(documents, chunk_ids)
            ],
        )


def activate_file_generation(
    *,
    file_id: str,
    user_id: str,
    generation: str,
    db_path: str | Path | None = None,
) -> None:
    """Atomically activate a staged generation and remove older generations."""
    with _connect(db_path) as connection:
        staged = connection.execute(
            """
            SELECT COUNT(*) AS n
            FROM bm25_chunks
            WHERE file_id = ? AND user_id = ? AND generation = ?
            """,
            (file_id, user_id, generation),
        ).fetchone()["n"]

        if not staged:
            raise RuntimeError(f"No staged BM25 chunks found for file {file_id}")

        connection.execute(
            """
            UPDATE bm25_chunks SET active = 0
            WHERE file_id = ? AND user_id = ?
            """,
            (file_id, user_id),
        )
        connection.execute(
            """
            UPDATE bm25_chunks SET active = 1
            WHERE file_id = ? AND user_id = ? AND generation = ?
            """,
            (file_id, user_id, generation),
        )
        connection.execute(
            """
            DELETE FROM bm25_chunks
            WHERE file_id = ? AND user_id = ? AND generation != ?
            """,
            (file_id, user_id, generation),
        )


def discard_file_generation(
    *,
    file_id: str,
    generation: str,
    db_path: str | Path | None = None,
) -> None:
    """Remove an unactivated generation after an ingestion failure."""
    with _connect(db_path) as connection:
        connection.execute(
            """
            DELETE FROM bm25_chunks
            WHERE file_id = ? AND generation = ? AND active = 0
            """,
            (file_id, generation),
        )


def delete_file_bm25(
    file_id: str,
    db_path: str | Path | None = None,
) -> None:
    """Delete every lexical-index generation associated with a file."""
    with _connect(db_path) as connection:
        connection.execute(
            "DELETE FROM bm25_chunks WHERE file_id = ?",
            (file_id,),
        )


def _build_match_query(query: str) -> str:
    # Quote each term to prevent user input from becoming FTS query syntax.
    # OR broadens recall; BM25 ranks the matching chunks.
    tokens = list(dict.fromkeys(tokenize(query)))
    return " OR ".join(f'"{token.replace(chr(34), chr(34) * 2)}"' for token in tokens)


def retrieve_bm25(
    store: QdrantVectorStore | None,
    query: str,
    user_id: str,
    conversation_id: str,
    eligible_file_ids: list[str],
    k: int = 8,
    *,
    db_path: str | Path | None = None,
) -> list[RetrievalHit]:
    """Retrieve BM25 chunks scoped to a user and conversation."""

    del store  # Retained for compatibility with the retrieval pipeline.

    if not query.strip() or k <= 0 or not eligible_file_ids:
        return []

    match_query = _build_match_query(query)
    if not match_query:
        return []

    file_placeholders = ",".join("?" for _ in eligible_file_ids)

    sql = f"""
        SELECT chunk_id, file_id, user_id, metadata_json, content,
               bm25(bm25_chunks) AS bm25_score
        FROM bm25_chunks
        WHERE bm25_chunks MATCH ?
          AND user_id = ?
          AND active = 1
          AND file_id IN ({file_placeholders})
          AND json_extract(metadata_json, '$.conversation_id') IN (?, ?)
        ORDER BY bm25(bm25_chunks) ASC
        LIMIT ?
    """

    with _connect(db_path) as connection:
        rows = connection.execute(
            sql,
            [
                match_query,
                user_id,
                *eligible_file_ids,
                "__workspace__",
                conversation_id,
                k,
            ],
        ).fetchall()

    hits: list[RetrievalHit] = []
    eligible_ids = set(eligible_file_ids)

    for rank, row in enumerate(rows, start=1):
        # Validate indexed ownership and eligibility.
        if row["user_id"] != user_id:
            continue

        if row["file_id"] not in eligible_ids:
            continue

        try:
            metadata = json.loads(row["metadata_json"])
        except (TypeError, json.JSONDecodeError):
            logger.warning("Skipping BM25 chunk with invalid metadata")
            continue

        # Defense in depth: validate all three identifiers.
        if (
            str(metadata.get("user_id")) != user_id
            or str(metadata.get("conversation_id"))
            not in {"__workspace__", conversation_id}
            or str(metadata.get("file_id")) != row["file_id"]
        ):
            continue

        hits.append(
            RetrievalHit(
                document=Document(
                    page_content=row["content"],
                    metadata=metadata,
                ),
                # Higher scores represent better matches.
                score=float(-row["bm25_score"]),
                source_method="bm25",
                rank=rank,
                debug={"chunk_id": row["chunk_id"]},
            )
        )

    return hits



def retrieve_all_file_chunks(
    *,
    user_id: str,
    eligible_file_ids: list[str],
    conversation_id: str = "__workspace__",
    db_path: str | Path | None = None,
    limit_per_file: int = 80,
) -> list[RetrievalHit]:
    """Load indexed chunks for each eligible file, independent of query similarity.

    Intended for explicit whole-workspace summaries, where semantic top-k retrieval
    can omit documents or sections. Results remain owner-, file-, and scope-scoped.
    """
    if not eligible_file_ids or limit_per_file <= 0:
        return []

    placeholders = ",".join("?" for _ in eligible_file_ids)
    sql = f"""
        SELECT chunk_id, file_id, user_id, metadata_json, content
        FROM bm25_chunks
        WHERE user_id = ?
          AND active = 1
          AND file_id IN ({placeholders})
          AND json_extract(metadata_json, '$.conversation_id') = ?
        ORDER BY file_id, CAST(json_extract(metadata_json, '$.chunk_index') AS INTEGER)
    """
    with _connect(db_path) as connection:
        rows = connection.execute(
            sql, [user_id, *eligible_file_ids, conversation_id]
        ).fetchall()

    per_file: dict[str, int] = {}
    hits: list[RetrievalHit] = []
    eligible = set(eligible_file_ids)
    for row in rows:
        file_id = str(row["file_id"])
        if row["user_id"] != user_id or file_id not in eligible:
            continue
        if per_file.get(file_id, 0) >= limit_per_file:
            continue
        try:
            metadata = json.loads(row["metadata_json"])
        except (TypeError, json.JSONDecodeError):
            continue
        if (
            str(metadata.get("user_id")) != user_id
            or str(metadata.get("file_id")) != file_id
            or str(metadata.get("conversation_id")) != conversation_id
        ):
            continue
        hits.append(
            RetrievalHit(
                document=Document(page_content=row["content"], metadata=metadata),
                score=1.0,
                source_method="indexed_document_chunks",
                rank=len(hits) + 1,
                debug={"chunk_id": row["chunk_id"]},
            )
        )
        per_file[file_id] = per_file.get(file_id, 0) + 1
    return hits

def stage_repository_chunks(
    *,
    repository_key: str,
    user_id: str,
    generation: str,
    documents: list[Document],
    chunk_ids: list[str],
    db_path: str | Path | None = None,
) -> None:
    """Stage repository chunks in the existing FTS5 index without activating them."""
    if len(documents) != len(chunk_ids):
        raise ValueError("Each repository document must have a matching chunk ID")
    for document in documents:
        metadata = document.metadata or {}
        if (
            str(metadata.get("user_id")) != user_id
            or metadata.get("source_type") != "github_repository"
            or not metadata.get("github_repo_id")
        ):
            raise ValueError("Repository chunk metadata failed ownership validation")
    with _connect(db_path) as connection:
        connection.execute(
            "DELETE FROM bm25_chunks WHERE file_id = ? AND user_id = ? AND generation = ?",
            (repository_key, user_id, generation),
        )
        connection.executemany(
            """INSERT INTO bm25_chunks
               (chunk_id, file_id, user_id, generation, active, metadata_json, content)
               VALUES (?, ?, ?, ?, 0, ?, ?)""",
            [
                (
                    chunk_id,
                    repository_key,
                    user_id,
                    generation,
                    json.dumps(doc.metadata, ensure_ascii=False),
                    doc.page_content,
                )
                for doc, chunk_id in zip(documents, chunk_ids)
            ],
        )


def activate_repository_generation(
    *,
    repository_key: str,
    user_id: str,
    generation: str,
    db_path: str | Path | None = None,
) -> None:
    """Activate the new repository index generation and retire its predecessors."""
    with _connect(db_path) as connection:
        staged = connection.execute(
            "SELECT COUNT(*) AS n FROM bm25_chunks WHERE file_id = ? AND user_id = ? AND generation = ?",
            (repository_key, user_id, generation),
        ).fetchone()["n"]
        if not staged:
            raise RuntimeError("No staged BM25 chunks found for repository")
        connection.execute(
            "UPDATE bm25_chunks SET active = 0 WHERE file_id = ? AND user_id = ?",
            (repository_key, user_id),
        )
        connection.execute(
            "UPDATE bm25_chunks SET active = 1 WHERE file_id = ? AND user_id = ? AND generation = ?",
            (repository_key, user_id, generation),
        )
        connection.execute(
            "DELETE FROM bm25_chunks WHERE file_id = ? AND user_id = ? AND generation != ?",
            (repository_key, user_id, generation),
        )


def delete_repository_bm25(
    repository_key: str,
    user_id: str,
    db_path: str | Path | None = None,
) -> None:
    with _connect(db_path) as connection:
        connection.execute(
            "DELETE FROM bm25_chunks WHERE file_id = ? AND user_id = ?",
            (repository_key, user_id),
        )


def retrieve_repository_bm25(
    query: str,
    user_id: str,
    repository_ids: list[int],
    k: int = 8,
    *,
    db_path: str | Path | None = None,
) -> list[RetrievalHit]:
    """Search active GitHub chunks only for the caller's selected repository IDs."""
    if not query.strip() or k <= 0 or not repository_ids:
        return []
    match_query = _build_match_query(query)
    if not match_query:
        return []
    keys = [f"github-repo:{repo_id}" for repo_id in repository_ids]
    placeholders = ",".join("?" for _ in keys)
    sql = f"""SELECT file_id, user_id, metadata_json, content, bm25(bm25_chunks) AS score
        FROM bm25_chunks WHERE bm25_chunks MATCH ? AND user_id = ? AND active = 1
        AND file_id IN ({placeholders})
        AND json_extract(metadata_json, '$.source_type') = 'github_repository'
        ORDER BY bm25(bm25_chunks) ASC LIMIT ?"""
    with _connect(db_path) as connection:
        rows = connection.execute(sql, [match_query, user_id, *keys, k]).fetchall()
    hits = []
    for rank, row in enumerate(rows, start=1):
        try:
            metadata = json.loads(row["metadata_json"])
        except (TypeError, json.JSONDecodeError):
            continue
        if str(metadata.get("user_id")) != user_id or str(
            metadata.get("github_repo_id")
        ) not in {str(x) for x in repository_ids}:
            continue
        hits.append(
            RetrievalHit(
                document=Document(page_content=row["content"], metadata=metadata),
                score=float(-row["score"]),
                source_method="bm25",
                rank=rank,
            )
        )
    return hits
