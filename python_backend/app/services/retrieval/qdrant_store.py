from __future__ import annotations

import uuid
from typing import Any

from qdrant_client import QdrantClient, models
from langchain_qdrant import QdrantVectorStore, RetrievalMode

from app.core.config import settings

DOCUMENTS_COLLECTION = "awc_documents"
TICKET_INTELLIGENCE_COLLECTION = "awc_ticket_intelligence"


def get_qdrant_client() -> QdrantClient:
    url = settings.qdrant_url.strip()
    if not url:
        raise RuntimeError("QDRANT_URL is not configured")
    kwargs: dict[str, Any] = {"url": url}
    if settings.qdrant_api_key.strip():
        kwargs["api_key"] = settings.qdrant_api_key.strip()
    return QdrantClient(**kwargs)


def get_qdrant_vector_store(*, collection_name: str, embeddings) -> QdrantVectorStore:
    client = get_qdrant_client()
    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=settings.qdrant_vector_size,
                distance=models.Distance.COSINE,
            ),
        )
    for field_name in (
        "user_id",
        "conversation_id",
        "file_id",
        "ticket_id",
        "customer_email",
        "index_version",
        "github_repo_id",
        "source_type",
    ):
        client.create_payload_index(
            collection_name=collection_name,
            field_name=f"metadata.{field_name}",
            field_schema=models.PayloadSchemaType.KEYWORD,
            wait=True,
        )

    client.create_payload_index(
        collection_name=collection_name,
        field_name="bm25_active",
        field_schema=models.PayloadSchemaType.BOOL,
        wait=True,
    )
    client.create_payload_index(
        collection_name=collection_name,
        field_name="repository_key",
        field_schema=models.PayloadSchemaType.KEYWORD,
        wait=True,
    )

    # Qdrant 1.20+ computes BM25 directly from this indexed payload field.
    # LangChain's QdrantVectorStore stores Document.page_content at the root.
    client.create_payload_index(
        collection_name=collection_name,
        field_name="page_content",
        field_schema=models.TextIndexParams(
            type=models.TextIndexType.TEXT,
            tokenizer=models.TokenizerType.WORD,
            lowercase=True,
            scoring=True,
        ),
        wait=True,
    )
    return QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
        distance=models.Distance.COSINE,
        retrieval_mode=RetrievalMode.DENSE,
    )


def delete_by_metadata(store: QdrantVectorStore, filters: dict[str, Any]) -> None:
    """Delete points matching LangChain/Qdrant metadata filter syntax."""
    qdrant_filter = to_qdrant_filter(filters)
    store.client.delete(
        collection_name=store.collection_name,
        points_selector=models.FilterSelector(filter=qdrant_filter),
        wait=True,
    )


def scroll_documents(
    store: QdrantVectorStore,
    filters: dict[str, Any],
    *,
    limit: int = 1000,
) -> list[tuple[str, str, dict[str, Any]]]:
    """Return (point id, text, metadata) for matching points, paginating safely."""
    qdrant_filter = to_qdrant_filter(filters)
    offset = None
    results: list[tuple[str, str, dict[str, Any]]] = []
    while True:
        points, offset = store.client.scroll(
            collection_name=store.collection_name,
            scroll_filter=qdrant_filter,
            limit=min(limit, 1000),
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for point in points:
            payload = point.payload or {}
            metadata = payload.get("metadata", payload)
            text = payload.get("page_content") or payload.get("text") or ""
            results.append((str(point.id), str(text), dict(metadata or {})))
        if offset is None:
            break
    return results


def to_qdrant_filter(value: Any) -> models.Filter:
    must: list[Any] = []
    should: list[Any] = []
    for key, expected in value.items():
        if key == "$and":
            for item in expected:
                must.extend(_conditions(item))
        elif key == "$or":
            for item in expected:
                should.extend(_conditions(item))
        else:
            must.extend(_field_conditions(key, expected))
    return models.Filter(must=must or None, should=should or None)


def _conditions(item: dict[str, Any]) -> list[Any]:
    output: list[Any] = []
    for key, expected in item.items():
        if key == "$or":
            output.append(
                models.Filter(
                    should=[c for child in expected for c in _conditions(child)]
                )
            )
        elif key == "$and":
            output.append(
                models.Filter(
                    must=[c for child in expected for c in _conditions(child)]
                )
            )
        else:
            output.extend(_field_conditions(key, expected))
    return output


def _field_conditions(key: str, expected: Any) -> list[Any]:
    field = f"metadata.{key}"
    if isinstance(expected, dict):
        if "$in" in expected:
            return [
                models.FieldCondition(
                    key=field, match=models.MatchAny(any=list(expected["$in"]))
                )
            ]
        if "$eq" in expected:
            expected = expected["$eq"]
        else:
            raise ValueError(
                f"Unsupported Qdrant filter operator for {key}: {expected}"
            )
    return [models.FieldCondition(key=field, match=models.MatchValue(value=expected))]


def stable_point_id(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        return str(uuid.uuid5(uuid.NAMESPACE_URL, value))
