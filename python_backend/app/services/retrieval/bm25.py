from __future__ import annotations

import logging
from typing import Any

from langchain_core.documents import Document
from qdrant_client import models

from app.services.retrieval.base import RetrievalHit
from app.services.retrieval.qdrant_store import (
    DOCUMENTS_COLLECTION,
    get_qdrant_client,
)

logger = logging.getLogger(__name__)


def _metadata_filter(**conditions: Any) -> models.Filter:
    """Build a Qdrant filter for fields stored under the LangChain metadata key."""
    must: list[Any] = []
    for key, value in conditions.items():
        field = key if key in {"bm25_active", "repository_key"} else f"metadata.{key}"
        if isinstance(value, list):
            must.append(
                models.FieldCondition(
                    key=field,
                    match=models.MatchAny(any=value),
                )
            )
        else:
            must.append(
                models.FieldCondition(
                    key=field,
                    match=models.MatchValue(value=value),
                )
            )
    return models.Filter(must=must)


def _set_payload(
    *,
    points: list[str] | None = None,
    query_filter: models.Filter | None = None,
    payload: dict[str, Any],
) -> None:
    client = get_qdrant_client()
    selector: Any
    if points is not None:
        if not points:
            return
        selector = models.PointIdsList(points=points)
    else:
        selector = models.FilterSelector(filter=query_filter)
    client.set_payload(
        collection_name=DOCUMENTS_COLLECTION,
        payload=payload,
        points=selector,
        wait=True,
    )


def stage_file_chunks(
    *,
    file_id: str,
    user_id: str,
    generation: str,
    documents: list[Document],
    chunk_ids: list[str],
    db_path: Any = None,
) -> None:
    """Mark newly uploaded Qdrant points as lexically staged, not active."""
    del db_path  # Kept temporarily for callers migrating from the SQLite API.
    if len(documents) != len(chunk_ids):
        raise ValueError("Each BM25 document must have a matching chunk ID")
    for document in documents:
        metadata = document.metadata or {}
        if (
            str(metadata.get("file_id")) != file_id
            or str(metadata.get("user_id")) != user_id
            or not metadata.get("conversation_id")
            or str(metadata.get("index_version")) != generation
        ):
            raise ValueError(
                "BM25 document metadata does not match the expected "
                "file, user, conversation, or generation scope."
            )
    _set_payload(
        points=chunk_ids,
        payload={"bm25_active": False},
    )


def activate_file_generation(
    *,
    file_id: str,
    user_id: str,
    generation: str,
    db_path: Any = None,
) -> None:
    """Activate the committed generation and deactivate older file generations."""
    del db_path
    client = get_qdrant_client()
    file_filter = _metadata_filter(file_id=file_id, user_id=user_id)
    generation_filter = _metadata_filter(
        file_id=file_id,
        user_id=user_id,
        index_version=generation,
    )

    staged_count = client.count(
        collection_name=DOCUMENTS_COLLECTION,
        count_filter=generation_filter,
        exact=True,
    ).count
    if not staged_count:
        raise RuntimeError(f"No staged BM25 chunks found for file {file_id}")

    # Deactivate all generations first. The newly committed generation is then
    # activated. A brief empty lexical window is safer than returning mixed versions.
    _set_payload(
        query_filter=file_filter,
        payload={"bm25_active": False},
    )
    _set_payload(
        query_filter=generation_filter,
        payload={"bm25_active": True},
    )


def discard_file_generation(
    *,
    file_id: str,
    generation: str,
    db_path: Any = None,
) -> None:
    """Delete points belonging to a failed, unactivated ingestion generation."""
    del db_path
    client = get_qdrant_client()
    query_filter = _metadata_filter(
        file_id=file_id,
        index_version=generation,
        bm25_active=False,
    )
    client.delete(
        collection_name=DOCUMENTS_COLLECTION,
        points_selector=models.FilterSelector(filter=query_filter),
        wait=True,
    )


def delete_file_bm25(file_id: str, db_path: Any = None) -> None:
    """Remove lexical-searchable Qdrant points for a deleted file."""
    del db_path
    client = get_qdrant_client()
    client.delete(
        collection_name=DOCUMENTS_COLLECTION,
        points_selector=models.FilterSelector(filter=_metadata_filter(file_id=file_id)),
        wait=True,
    )


def _hits_from_points(points: list[Any], *, source_method: str) -> list[RetrievalHit]:
    hits: list[RetrievalHit] = []
    for rank, point in enumerate(points, start=1):
        payload = point.payload or {}
        metadata = payload.get("metadata") or {}
        content = payload.get("page_content") or payload.get("text") or ""
        if not content or not isinstance(metadata, dict):
            continue
        hits.append(
            RetrievalHit(
                document=Document(page_content=str(content), metadata=dict(metadata)),
                score=float(point.score or 0.0),
                source_method=source_method,
                rank=rank,
                debug={"chunk_id": str(point.id)},
            )
        )
    return hits


def retrieve_bm25(
    store: Any,
    query: str,
    user_id: str,
    conversation_id: str,
    eligible_file_ids: list[str],
    k: int = 8,
    *,
    db_path: Any = None,
) -> list[RetrievalHit]:
    """Run Qdrant-native BM25 within the caller's authorized file scope."""
    del store, db_path
    if not query or not query.strip() or k <= 0 or not eligible_file_ids:
        return []

    query_filter = _metadata_filter(
        user_id=user_id,
        file_id=eligible_file_ids,
        bm25_active=True,
    )
    # Workspace knowledge and conversation attachments are both eligible,
    # but only for the authenticated user and the explicitly allowed file IDs.
    query_filter = models.Filter(
        must=query_filter.must,
        should=[
            models.FieldCondition(
                key="metadata.conversation_id",
                match=models.MatchValue(value="__workspace__"),
            ),
            models.FieldCondition(
                key="metadata.conversation_id",
                match=models.MatchValue(value=conversation_id),
            ),
        ],
    )
    response = get_qdrant_client().query_points(
        collection_name=DOCUMENTS_COLLECTION,
        query=models.TextQuery(text=query.strip()),
        using="page_content",
        query_filter=query_filter,
        limit=k,
        with_payload=True,
        with_vectors=False,
    )
    return _hits_from_points(response.points, source_method="bm25")


def retrieve_all_file_chunks(
    *,
    user_id: str,
    eligible_file_ids: list[str],
    conversation_id: str = "__workspace__",
    db_path: Any = None,
    limit_per_file: int = 80,
) -> list[RetrievalHit]:
    """Load all active chunks for eligible files without similarity ranking."""
    del db_path
    if not eligible_file_ids or limit_per_file <= 0:
        return []

    query_filter = _metadata_filter(
        user_id=user_id,
        file_id=eligible_file_ids,
        conversation_id=conversation_id,
        bm25_active=True,
    )
    client = get_qdrant_client()
    offset = None
    per_file: dict[str, int] = {}
    hits: list[RetrievalHit] = []

    while True:
        points, offset = client.scroll(
            collection_name=DOCUMENTS_COLLECTION,
            scroll_filter=query_filter,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for point in points:
            payload = point.payload or {}
            metadata = payload.get("metadata") or {}
            file_id = str(metadata.get("file_id", ""))
            content = payload.get("page_content") or payload.get("text") or ""
            if (
                not content
                or str(metadata.get("user_id")) != user_id
                or file_id not in set(eligible_file_ids)
                or str(metadata.get("conversation_id")) != conversation_id
                or payload.get("bm25_active") is not True
            ):
                continue
            if per_file.get(file_id, 0) >= limit_per_file:
                continue
            hits.append(
                RetrievalHit(
                    document=Document(
                        page_content=str(content),
                        metadata=dict(metadata),
                    ),
                    score=1.0,
                    source_method="indexed_document_chunks",
                    rank=len(hits) + 1,
                    debug={"chunk_id": str(point.id)},
                )
            )
            per_file[file_id] = per_file.get(file_id, 0) + 1
        if offset is None:
            break

    hits.sort(
        key=lambda hit: (
            str(hit.document.metadata.get("file_id", "")),
            int(hit.document.metadata.get("chunk_index", 0) or 0),
        )
    )
    for rank, hit in enumerate(hits, start=1):
        hit.rank = rank
    return hits


def stage_repository_chunks(
    *,
    repository_key: str,
    user_id: str,
    generation: str,
    documents: list[Document],
    chunk_ids: list[str],
    db_path: Any = None,
) -> None:
    """Mark already-uploaded GitHub repository points as staged."""
    del db_path
    if len(documents) != len(chunk_ids):
        raise ValueError("Each repository document must have a matching chunk ID")
    for document in documents:
        metadata = document.metadata or {}
        if (
            str(metadata.get("user_id")) != user_id
            or metadata.get("source_type") != "github_repository"
            or not metadata.get("github_repo_id")
            or str(metadata.get("index_version")) != generation
        ):
            raise ValueError("Repository chunk metadata failed ownership validation")
    _set_payload(
        points=chunk_ids,
        payload={"bm25_active": False, "repository_key": repository_key},
    )


def activate_repository_generation(
    *,
    repository_key: str,
    user_id: str,
    generation: str,
    db_path: Any = None,
) -> None:
    del db_path
    client = get_qdrant_client()
    repository_filter = _metadata_filter(
        repository_key=repository_key,
        user_id=user_id,
        source_type="github_repository",
    )
    generation_filter = _metadata_filter(
        repository_key=repository_key,
        user_id=user_id,
        source_type="github_repository",
        index_version=generation,
    )
    if not client.count(
        collection_name=DOCUMENTS_COLLECTION,
        count_filter=generation_filter,
        exact=True,
    ).count:
        raise RuntimeError("No staged BM25 chunks found for repository")
    _set_payload(
        query_filter=repository_filter,
        payload={"bm25_active": False},
    )
    _set_payload(
        query_filter=generation_filter,
        payload={"bm25_active": True},
    )


def delete_repository_bm25(
    repository_key: str,
    user_id: str,
    db_path: Any = None,
) -> None:
    del db_path
    get_qdrant_client().delete(
        collection_name=DOCUMENTS_COLLECTION,
        points_selector=models.FilterSelector(
            filter=_metadata_filter(
                repository_key=repository_key,
                user_id=user_id,
                source_type="github_repository",
            )
        ),
        wait=True,
    )


def retrieve_repository_bm25(
    query: str,
    user_id: str,
    repository_ids: list[int],
    k: int = 8,
    *,
    db_path: Any = None,
) -> list[RetrievalHit]:
    del db_path
    if not query or not query.strip() or k <= 0 or not repository_ids:
        return []
    response = get_qdrant_client().query_points(
        collection_name=DOCUMENTS_COLLECTION,
        query=models.TextQuery(text=query.strip()),
        using="page_content",
        query_filter=_metadata_filter(
            user_id=user_id,
            github_repo_id=[
                value for repo_id in repository_ids for value in (repo_id, str(repo_id))
            ],
            source_type="github_repository",
            bm25_active=True,
        ),
        limit=k,
        with_payload=True,
        with_vectors=False,
    )
    return _hits_from_points(response.points, source_method="bm25")
