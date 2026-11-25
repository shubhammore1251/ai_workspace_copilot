"""Re-index active documents using the current structure-aware chunking strategy.

Run from python_backend:
    python scripts/reindex_documents.py --dry-run
    python scripts/reindex_documents.py
    python scripts/reindex_documents.py --user-id <UUID>

This operation regenerates embeddings and lexical chunks. It can incur embedding
API usage and should be run once during a maintenance window after deployment.
"""
from __future__ import annotations

import argparse
import logging

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.file_record import FileRecord
from app.services.document_ingestion import ingest_file

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("reindex_documents")


def main() -> int:
    parser = argparse.ArgumentParser(description="Re-index active workspace and chat documents.")
    parser.add_argument("--user-id", help="Optionally re-index only one user's documents.")
    parser.add_argument("--dry-run", action="store_true", help="List files without re-indexing.")
    args = parser.parse_args()

    with SessionLocal() as db:
        statement = select(FileRecord).where(
            FileRecord.deletion_status == "active",
            FileRecord.ingestion_status == "completed",
        ).order_by(FileRecord.created_at.asc())
        if args.user_id:
            statement = statement.where(FileRecord.user_id == args.user_id)
        records = db.scalars(statement).all()
        logger.info("Found %s active indexed documents.", len(records))

        if args.dry_run:
            for record in records:
                logger.info(
                    "Would re-index file=%s user=%s name=%s",
                    record.id,
                    record.user_id,
                    record.original_filename,
                )
            return 0

        succeeded = 0
        failed = 0
        for record in records:
            try:
                chunks = ingest_file(db, record)
                succeeded += 1
                logger.info(
                    "Re-indexed file=%s name=%s chunks=%s",
                    record.id,
                    record.original_filename,
                    chunks,
                )
            except Exception:
                db.rollback()
                failed += 1
                logger.exception(
                    "Re-index failed for file=%s name=%s",
                    record.id,
                    record.original_filename,
                )

        logger.info("Re-index complete: succeeded=%s failed=%s", succeeded, failed)
        return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
