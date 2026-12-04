from __future__ import annotations

import argparse
import hashlib
import json
import sys
from typing import Any

from qdrant_client import QdrantClient, models

from app.core.config import settings


LOCAL_URL = "http://localhost:6333"
COLLECTIONS = ("awc_documents", "awc_ticket_intelligence")
BATCH_SIZE = 128

PAYLOAD_INDEXES = (
    ("metadata.user_id", models.PayloadSchemaType.KEYWORD),
    ("metadata.conversation_id", models.PayloadSchemaType.KEYWORD),
    ("metadata.file_id", models.PayloadSchemaType.KEYWORD),
    ("metadata.ticket_id", models.PayloadSchemaType.KEYWORD),
    ("metadata.customer_email", models.PayloadSchemaType.KEYWORD),
    ("metadata.index_version", models.PayloadSchemaType.KEYWORD),
    ("metadata.github_repo_id", models.PayloadSchemaType.KEYWORD),
    ("metadata.source_type", models.PayloadSchemaType.KEYWORD),
    ("bm25_active", models.PayloadSchemaType.BOOL),
    ("repository_key", models.PayloadSchemaType.KEYWORD),
)


def make_clients(direction: str):
    cloud = QdrantClient(
        url=settings.qdrant_url.strip(),
        api_key=settings.qdrant_api_key.strip(),
    )
    local = QdrantClient(url=LOCAL_URL)

    if direction == "cloud-to-local":
        return cloud, local
    return local, cloud


def point_hash(point: Any) -> str:
    content = json.dumps(
        {
            "vector": point.vector,
            "payload": point.payload or {},
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(content.encode()).hexdigest()


def read_points(client: QdrantClient, collection: str) -> dict[str, Any]:
    result = {}
    offset = None

    while True:
        points, offset = client.scroll(
            collection_name=collection,
            limit=BATCH_SIZE,
            offset=offset,
            with_payload=True,
            with_vectors=True,
        )

        for point in points:
            result[str(point.id)] = point

        if offset is None:
            break

    return result


def ensure_collection(
    source: QdrantClient,
    destination: QdrantClient,
    collection: str,
) -> None:
    if destination.collection_exists(collection):
        info = destination.get_collection(collection)
        vectors = info.config.params.vectors

        if isinstance(vectors, dict):
            raise RuntimeError(
                f"{collection}: destination uses named vectors; "
                "manual configuration review required."
            )

        source_vectors = source.get_collection(collection).config.params.vectors

        if (
            vectors.size != source_vectors.size
            or vectors.distance != source_vectors.distance
        ):
            raise RuntimeError(
                f"{collection}: source and destination vector configurations differ."
            )
    else:
        source_info = source.get_collection(collection)
        vectors = source_info.config.params.vectors

        if isinstance(vectors, dict):
            raise RuntimeError(
                f"{collection}: named vectors are not supported by this utility."
            )

        destination.create_collection(
            collection_name=collection,
            vectors_config=models.VectorParams(
                size=vectors.size,
                distance=vectors.distance,
            ),
            on_disk_payload=True,
        )

    for field, schema in PAYLOAD_INDEXES:
        destination.create_payload_index(
            collection_name=collection,
            field_name=field,
            field_schema=schema,
            wait=True,
        )

    destination.create_payload_index(
        collection_name=collection,
        field_name="page_content",
        field_schema=models.TextIndexParams(
            type=models.TextIndexType.TEXT,
            tokenizer=models.TokenizerType.WORD,
            lowercase=True,
            scoring=True,
        ),
        wait=True,
    )


def synchronize(
    source: QdrantClient,
    destination: QdrantClient,
    collection: str,
    *,
    execute: bool,
    overwrite_conflicts: bool,
) -> None:
    if not source.collection_exists(collection):
        print(f"\n[{collection}] Source collection does not exist; skipped.")
        return

    source_points = read_points(source, collection)
    destination_exists = destination.collection_exists(collection)

    destination_points = (
        read_points(destination, collection) if destination_exists else {}
    )

    missing = []
    conflicts = []
    identical = 0

    for point_id, point in source_points.items():
        existing = destination_points.get(point_id)

        if existing is None:
            missing.append(point)
        elif point_hash(point) == point_hash(existing):
            identical += 1
        else:
            conflicts.append(point)

    print(f"\nCollection: {collection}")
    print(f"Source points: {len(source_points)}")
    print(f"Destination points: {len(destination_points)}")
    print(f"New points: {len(missing)}")
    print(f"Identical points: {identical}")
    print(f"Conflicting points: {len(conflicts)}")

    if conflicts and not overwrite_conflicts:
        raise RuntimeError(
            f"{collection}: {len(conflicts)} conflicting IDs found. "
            "Resolve them or explicitly use --overwrite-conflicts."
        )

    if not execute:
        print("DRY RUN: no changes made.")
        return

    ensure_collection(source, destination, collection)

    to_write = missing + (conflicts if overwrite_conflicts else [])

    for start in range(0, len(to_write), BATCH_SIZE):
        batch = to_write[start : start + BATCH_SIZE]
        destination.upsert(
            collection_name=collection,
            points=[
                models.PointStruct(
                    id=point.id,
                    vector=point.vector,
                    payload=point.payload,
                )
                for point in batch
            ],
            wait=True,
        )
        print(f"Transferred {min(start + BATCH_SIZE, len(to_write))}/{len(to_write)}")

    verified = destination.count(
        collection_name=collection,
        exact=True,
    ).count

    print(f"Destination point count after transfer: {verified}")

    if verified < len(source_points):
        raise RuntimeError(
            f"{collection}: destination count is smaller than source count."
        )

    print(f"{collection}: transfer completed.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely synchronize Qdrant collections between cloud and local."
    )
    parser.add_argument(
        "direction",
        choices=("cloud-to-local", "local-to-cloud"),
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually perform writes. Without this flag, runs as dry-run.",
    )
    parser.add_argument(
        "--overwrite-conflicts",
        action="store_true",
        help="Overwrite destination points when the same ID has different data.",
    )
    args = parser.parse_args()

    if not settings.qdrant_url.strip() or not settings.qdrant_api_key.strip():
        parser.error("Cloud QDRANT_URL and QDRANT_API_KEY must be configured.")

    if args.overwrite_conflicts and not args.execute:
        parser.error("--overwrite-conflicts requires --execute.")

    source, destination = make_clients(args.direction)

    print(f"Direction: {args.direction}")
    print(f"Mode: {'EXECUTE' if args.execute else 'DRY RUN'}")
    print(f"Overwrite conflicts: {args.overwrite_conflicts}")

    try:
        for collection in COLLECTIONS:
            synchronize(
                source,
                destination,
                collection,
                execute=args.execute,
                overwrite_conflicts=args.overwrite_conflicts,
            )
    except Exception as exc:
        print(f"\nSynchronization stopped: {exc}", file=sys.stderr)
        return 1
    finally:
        source.close()
        destination.close()

    print("\nSynchronization finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
