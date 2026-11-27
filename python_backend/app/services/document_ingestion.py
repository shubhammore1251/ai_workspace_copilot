import csv
import logging
import re
import tempfile
import uuid
from datetime import datetime, timezone

import pandas as pd
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from app.llm import UsageContext
from app.llm.embeddings import TrackedOpenAIEmbeddings
from openpyxl import load_workbook
from pypdf import PdfReader
from docx import Document as DocxDocument

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.file_record import FileRecord
from app.services.b2_storage import download_file

from app.services.retrieval.bm25 import (
    activate_file_generation,
    delete_file_bm25,
    discard_file_generation,
    stage_file_chunks,
)

from app.services.media_extraction import (
    IMAGE_EXTENSIONS,
    extract_media_content,
    save_extraction,
)
from app.services.content_screening import screen_image, screen_text

from app.models.file_extraction import FileExtraction
from app.models.conversation import Conversation
from app.models.ticket_intelligence import TicketConversation


logger = logging.getLogger(__name__)

COLLECTION_NAME = "awc_documents"
CHUNK_SIZE = 2600  # approximately 450-650 tokens for typical support documents
CHUNK_OVERLAP = 320


def get_vector_store(
    usage_context: UsageContext | None = None,
) -> Chroma:
    if not settings.openai_api_key.strip():
        raise RuntimeError("OpenAI API key is not configured")

    embeddings = TrackedOpenAIEmbeddings(
        model=settings.openai_embedding_model,
        context=usage_context
        or UsageContext(
            workflow="document_ingestion",
            agent_name="document_ingestion",
            operation="document_embeddings",
        ),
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
                sections.append(
                    {
                        "text": text,
                        "source": f"page {page_number}",
                        "page": page_number,
                    }
                )

    elif extension == ".docx":
        document = DocxDocument(str(path))
        paragraph_text = []
        for paragraph in document.paragraphs:
            value = paragraph.text.strip()
            if not value:
                continue
            style_name = str(getattr(paragraph.style, "name", "") or "").casefold()
            if style_name.startswith(("heading", "title", "subtitle")):
                value = f"# {value}"
            paragraph_text.append(value)
        if paragraph_text:
            sections.append(
                {"text": "\n".join(paragraph_text), "source": "Document text"}
            )
        for table_index, table in enumerate(document.tables, start=1):
            lines = []
            for row in table.rows:
                values = [cell.text.replace("\n", " ").strip() for cell in row.cells]
                if any(values):
                    lines.append(" | ".join(values))
            if lines:
                sections.append(
                    {"text": "\n".join(lines), "source": f"Table {table_index}"}
                )

    elif extension == ".txt":
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if text:
            sections.append({"text": text, "source": "Webpage content"})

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
                sections.append(
                    {
                        "text": "\n".join(lines),
                        "source": "CSV rows",
                    }
                )

    elif extension == ".xls":
        # Legacy Excel support uses xlrd (declared in pyproject.toml).
        workbook = pd.ExcelFile(path, engine="xlrd")
        try:
            for sheet_name in workbook.sheet_names:
                frame = pd.read_excel(
                    workbook, sheet_name=sheet_name, header=None, nrows=10_000
                )
                lines = []
                rows = list(frame.itertuples(index=False, name=None))
                headers = (
                    [
                        str(value).strip()
                        if value is not None and not pd.isna(value)
                        else f"Column {index + 1}"
                        for index, value in enumerate(rows[0])
                    ]
                    if rows
                    else []
                )
                for row_number, row in enumerate(rows[1:], start=2):
                    values = [
                        f"{headers[index]}: {value}"
                        for index, value in enumerate(row)
                        if index < len(headers)
                        and value is not None
                        and str(value).strip()
                        and not pd.isna(value)
                    ]
                    if values:
                        lines.append(f"Row {row_number}: " + " | ".join(values))
                if lines:
                    sections.append(
                        {
                            "text": "\n".join(lines),
                            "source": f"Sheet: {sheet_name}",
                            "sheet": sheet_name,
                        }
                    )
        finally:
            workbook.close()

    elif extension == ".xlsx":
        workbook = load_workbook(
            path,
            read_only=True,
            data_only=True,
        )

        try:
            for worksheet in workbook.worksheets:
                lines = []
                rows = worksheet.iter_rows(values_only=True)
                headers = next(rows, None)
                header_names = [
                    str(value).strip()
                    if value is not None and str(value).strip()
                    else f"Column {index + 1}"
                    for index, value in enumerate(headers or ())
                ]
                for row_number, row in enumerate(rows, start=2):
                    values = [
                        f"{header_names[index]}: {value}"
                        for index, value in enumerate(row)
                        if index < len(header_names)
                        and value is not None
                        and str(value).strip()
                    ]
                    if values:
                        lines.append(f"Row {row_number}: " + " | ".join(values))
                if lines:
                    sections.append(
                        {
                            "text": "\n".join(lines),
                            "source": f"Sheet: {worksheet.title}",
                            "sheet": worksheet.title,
                        }
                    )
        finally:
            workbook.close()

    else:
        raise ValueError(f"Text ingestion is not supported for {extension}")

    return sections


def _is_heading_line(line: str) -> bool:
    """Detect common PDF/DOCX headings without requiring a layout model."""
    value = " ".join((line or "").split()).strip()
    if not value or len(value) > 140:
        return False
    if value.startswith(("#", "Article:", "KB ID:", "Section:", "Chapter ")):
        return True
    if re.match(r"^(?:\d+(?:\.\d+)*[.)]?\s+)[A-Z]", value):
        return True
    words = value.split()
    if len(words) <= 10 and value.endswith(":"):
        return True
    if (
        len(words) <= 9
        and value == value.title()
        and not value.endswith((".", "?", "!"))
    ):
        return True
    return False


def _is_subsection_heading(line: str) -> bool:
    value = " ".join((line or "").split()).strip()
    return bool(
        re.match(
            r"^(?:symptom|cause|fix|resolution|impact|steps|options|summary|recommendation|note|troubleshooting)\s*:",
            value,
            re.IGNORECASE,
        )
    )


def _is_primary_heading(line: str) -> bool:
    value = " ".join((line or "").split()).strip()
    if value.startswith(("#", "Article:")):
        return True
    if value.endswith(":"):
        return False
    if re.match(r"^(?:\d+(?:\.\d+)*[.)]?\s+)[A-Z]", value):
        return True
    return bool(
        value
        and len(value.split()) <= 9
        and value == value.title()
        and not value.endswith((".", "?", "!"))
    )


def _paragraph_units(text: str) -> list[str]:
    """Keep paragraphs and list items intact where possible."""
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    raw_blocks = re.split(r"\n\s*\n", normalized)
    units: list[str] = []
    for block in raw_blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        # Preserve short list steps as individual units so chunks do not start
        # halfway through a troubleshooting procedure.
        if len(lines) > 1 and all(
            re.match(r"^(?:[-*•]|\d+[.)])\s+", line) for line in lines
        ):
            units.extend(lines)
        else:
            units.append("\n".join(lines))
    return units


def split_text(text: str) -> list[str]:
    """Create overlapping, paragraph-aware chunks with sentence-safe fallbacks."""
    normalized = (text or "").strip()
    if not normalized:
        return []

    units = _paragraph_units(normalized)
    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        value = current.strip()
        if value:
            chunks.append(value)
        current = ""

    for unit in units:
        if len(unit) > CHUNK_SIZE:
            flush()
            # Oversized paragraphs are split at sentence boundaries first.
            sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", unit)
            piece = ""
            for sentence in sentences:
                if len(sentence) > CHUNK_SIZE:
                    if piece:
                        chunks.append(piece.strip())
                        piece = ""
                    position = 0
                    while position < len(sentence):
                        end = min(position + CHUNK_SIZE, len(sentence))
                        if end < len(sentence):
                            boundary = sentence.rfind(" ", position, end)
                            if boundary > position:
                                end = boundary
                        chunks.append(sentence[position:end].strip())
                        position = max(end, position + 1)
                    continue
                candidate = f"{piece} {sentence}".strip() if piece else sentence
                if len(candidate) <= CHUNK_SIZE:
                    piece = candidate
                else:
                    if piece:
                        chunks.append(piece.strip())
                    piece = sentence
            if piece:
                chunks.append(piece.strip())
            continue

        candidate = f"{current}\n\n{unit}".strip() if current else unit
        if len(candidate) <= CHUNK_SIZE:
            current = candidate
        else:
            flush()
            current = unit

    flush()

    # Add a small tail of the previous chunk for continuity, but only at a
    # paragraph/word boundary. The main chunk remains independently readable.
    if len(chunks) <= 1 or CHUNK_OVERLAP <= 0:
        return chunks

    overlapped: list[str] = []
    previous = ""
    for chunk in chunks:
        if previous:
            tail = previous[-CHUNK_OVERLAP:]
            boundary = tail.find("\n")
            if boundary >= 0:
                tail = tail[boundary + 1 :]
            else:
                boundary = tail.find(" ")
                if boundary >= 0:
                    tail = tail[boundary + 1 :]
            combined = f"{tail.strip()}\n{chunk}".strip()
            overlapped.append(combined[: CHUNK_SIZE + CHUNK_OVERLAP])
        else:
            overlapped.append(chunk)
        previous = chunk
    return overlapped


def _expand_structured_sections(sections: list[dict]) -> list[dict]:
    """Split extracted pages into article- and subsection-aware sections."""
    expanded: list[dict] = []
    for section in sections:
        lines = str(section.get("text") or "").splitlines()
        parent_title = str(section.get("section_title") or "")
        current_title = parent_title
        current_lines: list[str] = []

        def flush() -> None:
            nonlocal current_lines
            body = "\n".join(line for line in current_lines if line).strip()
            if not body:
                current_lines = []
                return
            item = {**section, "text": body}
            if current_title:
                item["section_title"] = current_title
                item["heading_path"] = current_title
                if parent_title and parent_title not in body:
                    item["text"] = f"{parent_title}\n{body}"
            expanded.append(item)
            current_lines = []

        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                current_lines.append("")
                continue
            if _is_primary_heading(line):
                flush()
                parent_title = line.lstrip("#").strip()
                current_title = parent_title
                current_lines = [line]
                continue
            if _is_subsection_heading(line) or (
                _is_heading_line(line) and line.endswith(":")
            ):
                flush()
                label = line.split(":", 1)[0].strip()
                current_title = f"{parent_title} — {label}" if parent_title else label
                current_lines = [line]
                continue
            current_lines.append(line)

        flush()

    return expanded


def build_documents_from_sections(
    file_record: FileRecord,
    sections: list[dict],
) -> list[Document]:
    """Build structure-aware chunks with owner, scope, and source metadata."""

    ticket_conversation_id = getattr(file_record, "ticket_conversation_id", None)
    scope_id = (
        str(ticket_conversation_id)
        if ticket_conversation_id
        else (
            str(file_record.conversation_id)
            if file_record.conversation_id
            else "__workspace__"
        )
    )
    documents = []
    chunk_index = 0

    for section in _expand_structured_sections(sections):
        for chunk in split_text(section["text"]):
            metadata = {
                "user_id": str(file_record.user_id),
                "conversation_id": scope_id,
                "scope": (
                    "ticket"
                    if ticket_conversation_id
                    else (
                        "conversation" if file_record.conversation_id else "workspace"
                    )
                ),
                "file_id": str(file_record.id),
                "filename": file_record.original_filename,
                "source": section["source"],
                "chunk_index": chunk_index,
            }

            message_id = getattr(file_record, "message_id", None)
            if message_id is not None:
                metadata["message_id"] = str(message_id)
            if ticket_conversation_id:
                metadata["ticket_id"] = str(file_record.ticket_id)
                metadata["ticket_conversation_id"] = str(ticket_conversation_id)
                if getattr(file_record, "ticket_message_id", None):
                    metadata["ticket_message_id"] = str(file_record.ticket_message_id)

            if "page" in section:
                metadata["page"] = section["page"]
            if section.get("section_title"):
                metadata["section_title"] = str(section["section_title"])[:240]
            if section.get("heading_path"):
                metadata["heading_path"] = str(section["heading_path"])[:500]
            metadata["chunk_strategy"] = "structure_aware_v2"

            if "sheet" in section:
                metadata["sheet"] = section["sheet"]

            documents.append(
                Document(
                    page_content=chunk,
                    metadata=metadata,
                )
            )

            chunk_index += 1

    return documents


def build_documents(
    file_record: FileRecord,
    path: Path,
) -> list[Document]:
    sections = extract_sections(path, file_record.extension)
    return build_documents_from_sections(file_record, sections)


def delete_file_vectors(file_id: uuid.UUID) -> None:
    """Delete dense and lexical chunks associated with a file."""
    store = get_vector_store()
    store.delete(where={"file_id": str(file_id)})
    # Only remove lexical chunks after dense-vector deletion succeeds.
    delete_file_bm25(str(file_id))


def update_ingestion_progress(
    db: Session,
    file_id: uuid.UUID,
    *,
    stage: str,
    progress: int,
    status: str = "processing",
    error: str | None = None,
) -> None:
    """Persist user-visible ingestion progress in the file metadata JSON."""
    record = db.get(FileRecord, file_id)
    if record is None:
        return

    metadata = dict(getattr(record, "artifact_metadata", None) or {})
    metadata["ingestion"] = {
        "stage": stage,
        "progress": max(0, min(100, int(progress))),
        "error": error,
    }
    record.artifact_metadata = metadata
    record.ingestion_status = status
    record.last_ingestion_heartbeat = datetime.now(timezone.utc)
    db.commit()


def ingest_file(db: Session, file_record: FileRecord) -> int:
    """Index a workspace document or conversation attachment atomically."""

    file_id = file_record.id
    user_id = file_record.user_id
    conversation_id = file_record.conversation_id
    ticket_id = getattr(file_record, "ticket_id", None)
    ticket_conversation_id = getattr(file_record, "ticket_conversation_id", None)
    file_role = getattr(file_record, "file_role", "upload")
    is_workspace_file = file_role == "workspace_document"
    is_ticket_file = ticket_id is not None and ticket_conversation_id is not None

    if is_ticket_file:
        ticket_conversation = db.scalar(
            select(TicketConversation).where(
                TicketConversation.id == ticket_conversation_id,
                TicketConversation.ticket_id == ticket_id,
                TicketConversation.user_id == user_id,
            )
        )
        if ticket_conversation is None:
            raise ValueError(
                "Ticket conversation is missing or does not belong to the file owner."
            )
    elif conversation_id is None and not is_workspace_file:
        raise ValueError(
            "A file must belong to a global conversation, ticket conversation, or workspace."
        )
    elif conversation_id is not None:
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        if conversation is None:
            raise ValueError(
                "Global conversation is missing or does not belong to the file owner."
            )

    if is_ticket_file:
        scope_predicate = (FileRecord.ticket_id == ticket_id) & (
            FileRecord.ticket_conversation_id == ticket_conversation_id
        )
    elif is_workspace_file:
        scope_predicate = FileRecord.conversation_id.is_(
            None
        ) & FileRecord.ticket_conversation_id.is_(None)
    else:
        scope_predicate = FileRecord.conversation_id == conversation_id
    current_record = db.scalar(
        select(FileRecord).where(
            FileRecord.id == file_id,
            FileRecord.user_id == user_id,
            scope_predicate,
            FileRecord.file_role == file_role,
            FileRecord.deletion_status == "active",
        )
    )

    if current_record is None:
        raise ValueError(
            "Cannot ingest this file because it is unavailable, "
            "pending deletion, or outside the requested conversation."
        )

    # Use the freshly loaded, validated record from this point onward.
    file_record = current_record
    supported_extensions = {
        ".pdf",
        ".csv",
        ".txt",
        ".xlsx",
        ".xls",
        ".docx",
        *IMAGE_EXTENSIONS,
    }
    if file_record.extension.lower() not in supported_extensions:
        raise ValueError("This file type is no longer supported for ingestion.")

    generation = str(uuid.uuid4())

    update_ingestion_progress(db, file_id, stage="extracting", progress=10)

    store = None
    new_ids: list[str] = []

    try:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"source{file_record.extension}"
            download_file(file_record.storage_key, path)

            if file_record.extension in IMAGE_EXTENSIONS:
                # Inspect the actual image bytes before vision extraction and indexing.
                screening = (file_record.artifact_metadata or {}).get(
                    "content_screening", {}
                )
                if (
                    screening.get("status") != "passed"
                    or screening.get("sha256") != file_record.sha256
                ):
                    screen_image(path, file_record.extension)
                extraction_type = "image_description"
                model_name = (
                    settings.huggingface_vision_model
                    if settings.media_provider.strip().lower() == "huggingface"
                    else settings.openai_vision_model
                )

                # Persist extraction state before calling the external API.
                save_extraction(
                    db,
                    file_record,
                    extraction_type=extraction_type,
                    model_name=model_name,
                    status="processing",
                )
                db.commit()

                extracted_text, extraction_type, model_name = extract_media_content(
                    path,
                    file_record.extension,
                    file_record=file_record,
                )

                screen_text(extracted_text)
                save_extraction(
                    db,
                    file_record,
                    extraction_type=extraction_type,
                    model_name=model_name,
                    status="completed",
                    extracted_text=extracted_text,
                )

                source = "Image description"

                documents = build_documents_from_sections(
                    file_record,
                    [{"text": extracted_text, "source": source}],
                )

            else:
                sections = extract_sections(path, file_record.extension)
                # Screen extracted text before it is persisted as extraction data or indexed.
                screening = (file_record.artifact_metadata or {}).get(
                    "content_screening", {}
                )
                if (
                    screening.get("status") != "passed"
                    or screening.get("sha256") != file_record.sha256
                ):
                    screen_text(
                        "\n\n".join(section.get("text", "") for section in sections)
                    )
                documents = build_documents_from_sections(file_record, sections)

        update_ingestion_progress(db, file_id, stage="chunking", progress=35)

        if not documents:
            raise ValueError("No extractable text was found in this document.")

        # Verify that the same file still belongs to this conversation
        # before writing the new index.
        eligible_record = db.scalar(
            select(FileRecord).where(
                FileRecord.id == file_id,
                FileRecord.user_id == user_id,
                scope_predicate,
                FileRecord.file_role == file_role,
                FileRecord.deletion_status == "active",
            )
        )

        if eligible_record is None:
            raise RuntimeError(
                "The file became unavailable before indexing could complete."
            )

        update_ingestion_progress(
            db, file_id, stage="generating_embeddings", progress=60
        )
        store = get_vector_store(
            usage_context=UsageContext(
                workflow="document_ingestion",
                agent_name="document_ingestion",
                operation="document_embeddings",
                user_id=file_record.user_id,
                ticket_id=file_record.ticket_id,
                metadata={"file_id": str(file_record.id)},
            )
        )

        # Every Chroma/BM25 document carries workspace or conversation scope.
        for document in documents:
            document.metadata["index_version"] = generation

        new_ids = [
            str(uuid.uuid5(file_id, f"{generation}:{index}"))
            for index in range(len(documents))
        ]

        # Capture old vectors before adding the replacement generation.
        existing = store.get(
            where={"file_id": str(file_id)},
            include=["metadatas"],
        )
        old_ids = existing["ids"]

        # Add new vectors. The old generation remains until the new one
        # has been staged and committed successfully.
        store.add_documents(
            documents=documents,
            ids=new_ids,
        )

        # Confirm that the database record still exists and remains scoped.
        db_record = db.scalar(
            select(FileRecord).where(
                FileRecord.id == file_id,
                FileRecord.user_id == user_id,
                scope_predicate,
                FileRecord.file_role == file_role,
                FileRecord.deletion_status == "active",
            )
        )

        if db_record is None:
            raise RuntimeError(
                "The file was removed or changed conversation during ingestion."
            )

        update_ingestion_progress(db, file_id, stage="indexing", progress=85)

        # Stage lexical chunks. stage_file_chunks stores document metadata,
        # including conversation_id, in metadata_json.
        stage_file_chunks(
            file_id=str(file_id),
            user_id=str(user_id),
            generation=generation,
            documents=documents,
            chunk_ids=new_ids,
        )

        db_record.ingestion_status = "completed"
        db.commit()

        # Activate BM25 only after the database commit succeeds.
        activate_file_generation(
            file_id=str(file_id),
            user_id=str(user_id),
            generation=generation,
        )
        update_ingestion_progress(
            db, file_id, stage="completed", progress=100, status="completed"
        )

        # Remove stale vectors on a best-effort basis.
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

    except Exception as exc:
        db.rollback()

        # Discard only this attempt's inactive BM25 generation.
        try:
            discard_file_generation(
                file_id=str(file_id),
                generation=generation,
            )
        except Exception:
            logger.exception(
                "Failed to clean up staged BM25 generation for file %s",
                file_id,
            )

        # Remove only the vectors written by this failed attempt.
        if store is not None and new_ids:
            try:
                store.delete(ids=new_ids)
            except Exception:
                logger.exception(
                    "Failed to clean up incomplete vector generation for file %s",
                    file_id,
                )

        logger.exception(
            "Document ingestion failed for file %s",
            file_id,
        )

        # Persist failure status only if the file still exists.
        try:
            extraction = db.get(FileExtraction, file_id)

            if extraction is not None:
                extraction.status = "failed"
                extraction.error_message = str(exc)[:2000] or type(exc).__name__

            current_record = db.get(FileRecord, file_id)

            if current_record is not None:
                metadata = dict(current_record.artifact_metadata or {})
                metadata["ingestion"] = {
                    "stage": "failed",
                    "progress": int(
                        (metadata.get("ingestion") or {}).get("progress", 0)
                    ),
                    "error": str(exc)[:500] or type(exc).__name__,
                }
                current_record.artifact_metadata = metadata
                current_record.ingestion_status = "failed"
                current_record.last_ingestion_heartbeat = datetime.now(timezone.utc)

            db.commit()

        except Exception:
            db.rollback()
            logger.exception(
                "Failed to persist ingestion failure status for file %s",
                file_id,
            )

        raise
