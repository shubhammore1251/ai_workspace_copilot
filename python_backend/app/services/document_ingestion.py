import csv
import logging
import tempfile
import uuid
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.file_record import FileRecord
from app.services.b2_storage import download_file

logger = logging.getLogger(__name__)

COLLECTION_NAME = "awc_documents"
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200


def get_vector_store() -> Chroma:
    if not settings.openai_api_key.strip():
        raise RuntimeError("OpenAI API key is not configured")

    embeddings = OpenAIEmbeddings(
        model=settings.openai_embedding_model,
        api_key=settings.openai_api_key,
    )

    persist_directory = Path(settings.chroma_persist_directory)
    if not persist_directory.is_absolute():
        persist_directory = Path.cwd() / persist_directory

    persist_directory.mkdir(parents=True, exist_ok=True)

    return Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=str(persist_directory),
        embedding_function=embeddings,
    )


def extract_sections(path: Path, extension: str) -> list[dict]:
    """Extract text while retaining useful source-location metadata."""
    sections = []

    if extension == ".pdf":
        reader = PdfReader(str(path), strict=True)

        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported")

        for page_number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()

            if text:
                sections.append({
                    "text": text,
                    "source": f"page {page_number}",
                    "page": page_number,
                })

    elif extension == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            rows = list(reader)

        if rows:
            headers = rows[0]
            lines = []

            for row_number, row in enumerate(rows[1:], start=2):
                values = [
                    f"{headers[index]}: {value}"
                    for index, value in enumerate(row)
                    if index < len(headers) and value.strip()
                ]

                if values:
                    lines.append(f"Row {row_number}: " + " | ".join(values))

            if lines:
                sections.append({
                    "text": "\n".join(lines),
                    "source": "CSV rows",
                })

    elif extension == ".xlsx":
        workbook = load_workbook(
            path,
            read_only=True,
            data_only=True,
        )

        try:
            for worksheet in workbook.worksheets:
                lines = []

                for row_number, row in enumerate(
                    worksheet.iter_rows(values_only=True),
                    start=1,
                ):
                    values = [
                        f"Column {index + 1}: {value}"
                        for index, value in enumerate(row)
                        if value is not None and str(value).strip()
                    ]

                    if values:
                        lines.append(
                            f"Row {row_number}: " + " | ".join(values)
                        )

                if lines:
                    sections.append({
                        "text": "\n".join(lines),
                        "source": f"Sheet: {worksheet.title}",
                        "sheet": worksheet.title,
                    })
        finally:
            workbook.close()

    else:
        raise ValueError(
            f"Text ingestion is not supported for {extension}"
        )

    return sections


def split_text(text: str) -> list[str]:
    """Split text into overlapping chunks without losing characters."""
    text = text.strip()

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))

        if end < len(text):
            boundary = text.rfind("\n", start + CHUNK_SIZE // 2, end)

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        next_start = end - CHUNK_OVERLAP
        start = max(start + 1, next_start)

    return chunks


def build_documents(file_record: FileRecord, path: Path) -> list[Document]:
    sections = extract_sections(path, file_record.extension)
    documents = []
    chunk_index = 0

    for section in sections:
        for chunk in split_text(section["text"]):
            metadata = {
                "user_id": str(file_record.user_id),
                "file_id": str(file_record.id),
                "filename": file_record.original_filename,
                "source": section["source"],
                "chunk_index": chunk_index,
            }

            if "page" in section:
                metadata["page"] = section["page"]

            if "sheet" in section:
                metadata["sheet"] = section["sheet"]

            documents.append(
                Document(page_content=chunk, metadata=metadata)
            )
            chunk_index += 1

    return documents


def delete_file_vectors(file_id: uuid.UUID) -> None:
    """Delete all Chroma chunks associated with a file."""
    store = get_vector_store()
    store.delete(where={"file_id": str(file_id)})


def ingest_file(db: Session, file_record: FileRecord) -> int:
    """Index a file while preserving the previous index on failure."""
    file_id = file_record.id
    generation = str(uuid.uuid4())

    file_record.ingestion_status = "processing"
    db.commit()

    store = None
    new_ids: list[str] = []

    try:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"source{file_record.extension}"
            download_file(file_record.storage_key, path)
            documents = build_documents(file_record, path)

        if not documents:
            raise ValueError(
                "No extractable text was found in this document"
            )

        store = get_vector_store()

        # Record the generation so incomplete indexing can be cleaned up.
        for document in documents:
            document.metadata["index_version"] = generation

        new_ids = [
            str(uuid.uuid5(file_id, f"{generation}:{index}"))
            for index in range(len(documents))
        ]

        # Capture the old IDs before adding the replacement generation.
        existing = store.get(
            where={"file_id": str(file_id)},
            include=["metadatas"],
        )
        old_ids = existing["ids"]

        # Add the new generation while preserving the previous index.
        store.add_documents(documents=documents, ids=new_ids)

        db_record = db.get(FileRecord, file_id)
        if db_record is None:
            raise RuntimeError("File record disappeared during ingestion")

        # Persist the successful index before cleaning up old chunks.
        # If this commit fails, the exception handler removes the new chunks
        # while the old generation is still available.
        db_record.ingestion_status = "completed"
        db.commit()

        # Cleanup is best-effort: a Chroma deletion failure must not cause
        # the exception handler to remove the successfully indexed generation.
        stale_ids = [item_id for item_id in old_ids if item_id not in new_ids]
        if stale_ids:
            try:
                store.delete(ids=stale_ids)
            except Exception:
                logger.exception(
                    "New index succeeded, but stale vector cleanup failed "
                    "for file %s. Duplicate chunks may remain until cleanup.",
                    file_id,
                )

        return len(documents)

    except Exception:
        db.rollback()

        # Remove chunks from this failed attempt, not the previous index.
        if store is not None and new_ids:
            try:
                store.delete(ids=new_ids)
            except Exception:
                logger.exception(
                    "Failed to clean up incomplete vector generation "
                    "for file %s",
                    file_id,
                )

        logger.exception("Document ingestion failed for file %s", file_id)

        try:
            current_record = db.get(FileRecord, file_id)
            if current_record is not None:
                current_record.ingestion_status = "failed"
                db.commit()
        except Exception:
            db.rollback()
            logger.exception(
                "Failed to persist ingestion failure status for file %s",
                file_id,
            )

        raise
