"""One-time migration: enable Qdrant-native BM25 on existing document points.

Run after deploying the updated qdrant-client dependency and before enabling
the new retrieval implementation in production:
    python tools/migrate_qdrant_bm25.py
"""

from __future__ import annotations

from qdrant_client import models

from app.services.retrieval.qdrant_store import (
    DOCUMENTS_COLLECTION,
    get_qdrant_client,
)


def main() -> None:
    client = get_qdrant_client()
    if not client.collection_exists(DOCUMENTS_COLLECTION):
        print(
            f"Collection {DOCUMENTS_COLLECTION!r} does not exist; nothing to migrate."
        )
        return

    client.create_payload_index(
        collection_name=DOCUMENTS_COLLECTION,
        field_name="page_content",
        field_schema=models.TextIndexParams(
            type=models.TextIndexType.TEXT,
            tokenizer=models.TokenizerType.WORD,
            lowercase=True,
            scoring=True,
        ),
        wait=True,
    )
    client.create_payload_index(
        collection_name=DOCUMENTS_COLLECTION,
        field_name="bm25_active",
        field_schema=models.PayloadSchemaType.BOOL,
        wait=True,
    )

    offset = None
    migrated = 0
    while True:
        points, offset = client.scroll(
            collection_name=DOCUMENTS_COLLECTION,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        ids = []
        for point in points:
            payload = point.payload or {}
            metadata = payload.get("metadata") or {}
            if (
                payload.get("page_content")
                and isinstance(metadata, dict)
                and metadata.get("user_id")
                and (
                    metadata.get("file_id")
                    or (
                        metadata.get("source_type") == "github_repository"
                        and metadata.get("github_repo_id") is not None
                    )
                )
            ):
                ids.append(point.id)

        if ids:
            client.set_payload(
                collection_name=DOCUMENTS_COLLECTION,
                payload={"bm25_active": True},
                points=models.PointIdsList(points=ids),
                wait=True,
            )
            migrated += len(ids)

        if offset is None:
            break

    print(
        f"Qdrant-native BM25 migration completed. Activated {migrated} existing points."
    )


if __name__ == "__main__":
    main()
