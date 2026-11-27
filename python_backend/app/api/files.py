import asyncio
import csv
import hashlib
import logging
import os
import re
import tempfile
import zipfile
import uuid
from pathlib import Path
from io import BytesIO
from urllib.parse import quote
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader
from docx import Document as DocxDocument
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_workspace_user, require_csrf
from app.db.session import get_db
from app.models.file_record import FileRecord
from app.models.file_extraction import FileExtraction
from app.models.user import User
from app.schemas.files import FileDeleteResponse, FileMetadataResponse
from app.services.b2_storage import (
    build_object_key,
    delete_file as b2_delete_file,
    get_file_object,
    upload_file as b2_upload_file,
)

from app.schemas.files import FileIngestionResponse, FileExtractionResponse
from app.services.document_ingestion import delete_file_vectors
from app.services.content_screening import (
    ContentRejectedError,
    ContentScreeningUnavailableError,
    screen_uploaded_file,
)
from tools.web_scraper import scrape_public_page, fetch_public_document
from app.workers.tasks import ingest_document

from fastapi import Form, Query
from pydantic import BaseModel, Field
from app.models.conversation import Conversation, Message
from app.models.ticket_intelligence import TicketConversation, TicketConversationMessage
from app.models.support_ticket import SupportTicket

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/files", tags=["Files"])

# Upload limits
MIB = 1024 * 1024
MAX_UPLOAD_BYTES = 20 * MIB
MAX_WORKSPACE_SOURCES = 20  # fallback only; configured limits are authoritative
MAX_TABULAR_BYTES = 10 * MIB
MAX_MEDIA_BYTES = 10 * MIB

MAX_CSV_ROWS = 10_000
MAX_XLSX_ROWS = 10_000
MAX_COLUMNS = 50
MAX_CELL_CHARS = 5_000
MAX_PDF_PAGES = 100
MAX_ARCHIVE_ENTRIES = 2_000
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 100 * MIB
MAX_IMAGE_PIXELS = 40_000_000

ALLOWED_EXTENSIONS = {
    ".csv",
    ".txt",
    ".xlsx",
    ".xls",
    ".docx",
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}

SUPPORTED_INGESTION_EXTENSIONS = {
    ".pdf",
    ".csv",
    ".txt",
    ".xlsx",
    ".xls",
    ".docx",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}

CONTENT_TYPES = {
    ".txt": "text/plain; charset=utf-8",
    ".csv": "text/csv",
    ".xls": "application/vnd.ms-excel",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def reserve_workspace_source_slot(db: Session, user_id: uuid.UUID) -> int:
    """Lock the owner row and enforce the workspace source cap transactionally.

    The lock is held until the caller commits or rolls back the source record,
    serializing concurrent uploads/URL ingestions for the same owner.
    """
    locked_user_id = db.scalar(
        select(User.id).where(User.id == user_id).with_for_update()
    )
    if locked_user_id is None:
        raise HTTPException(
            status_code=401, detail="Authenticated user no longer exists"
        )

    from app.services.usage_limits import effective_limits

    limits, unlimited = effective_limits(db, user_id)
    workspace_limit = limits["workspace_documents"]

    current_count = (
        db.scalar(
            select(func.count(FileRecord.id)).where(
                FileRecord.user_id == user_id,
                FileRecord.conversation_id.is_(None),
                FileRecord.file_role == "workspace_document",
                FileRecord.deletion_status == "active",
            )
        )
        or 0
    )

    if not unlimited and current_count >= workspace_limit:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "USAGE_LIMIT_REACHED",
                "metric": "workspace_documents",
                "message": "Workspace document limit reached.",
                "used": current_count,
                "limit": workspace_limit,
                "remaining": 0,
                "timezone": "UTC",
            },
        )

    return current_count


def serialize_file_record(record: FileRecord) -> dict:
    """Serialize safe file metadata and a backend-mediated download URL."""
    payload = FileMetadataResponse.model_validate(record).model_dump(mode="python")
    ingestion = (record.artifact_metadata or {}).get("ingestion", {})
    payload["ingestion_progress"] = ingestion.get("progress", 0)
    payload["ingestion_stage"] = ingestion.get("stage", "queued")
    payload["ingestion_error"] = ingestion.get("error")
    if record.ticket_conversation_id:
        payload["download_url"] = (
            f"/api/v1/files/{record.id}/download?scope=ticket&ticket_id={record.ticket_id}"
            f"&ticket_conversation_id={record.ticket_conversation_id}"
        )
    elif record.conversation_id:
        payload["download_url"] = (
            f"/api/v1/files/{record.id}/download?conversation_id={record.conversation_id}"
        )
    elif record.file_role == "workspace_document":
        payload["download_url"] = f"/api/v1/files/{record.id}/download?scope=workspace"
    return payload


def clean_filename(filename: str) -> str:
    """Keep a safe display filename; never use it as the B2 object key."""
    filename = filename.replace("\\", "/").split("/")[-1]
    filename = re.sub(r"[\x00-\x1f\x7f]", "", filename).strip()

    if not filename or filename in {".", ".."}:
        raise HTTPException(400, "Invalid filename")

    if len(filename) > 255:
        raise HTTPException(400, "Filename is too long")

    return filename


def validate_txt(path: Path) -> None:
    try:
        content = path.read_text(encoding="utf-8-sig", errors="strict")
        if "\x00" in content:
            raise ValueError("Text files must not contain binary null bytes")
        if len(content) > 500_000:
            raise ValueError("Text file contains too much content")
    except UnicodeDecodeError as exc:
        raise ValueError("Text files must use UTF-8 encoding") from exc


def validate_csv(path: Path) -> None:
    rows = 0

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.reader(csv_file, strict=True)

            for row in reader:
                rows += 1

                if rows > MAX_CSV_ROWS:
                    raise ValueError("CSV contains too many rows")

                if len(row) > MAX_COLUMNS:
                    raise ValueError("CSV contains too many columns")

                if any(len(cell) > MAX_CELL_CHARS for cell in row):
                    raise ValueError("CSV contains an oversized cell")

    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("CSV is not a valid UTF-8 CSV file") from exc


def validate_office_archive(path: Path) -> None:
    """Reject ZIP bombs and oversized Office package structures before parsing."""
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ARCHIVE_ENTRIES:
                raise ValueError("Office document contains too many internal files")
            total_uncompressed = 0
            for entry in entries:
                total_uncompressed += entry.file_size
                if total_uncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                    raise ValueError("Office document expands beyond the allowed size")
                if entry.file_size > 0 and entry.compress_size == 0:
                    raise ValueError(
                        "Office document contains an invalid compressed entry"
                    )
                if (
                    entry.compress_size > 0
                    and entry.file_size / entry.compress_size > 200
                ):
                    raise ValueError("Office document compression ratio is unsafe")
    except ValueError:
        raise
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Invalid Office document package") from exc


def validate_xlsx(path: Path) -> None:
    validate_office_archive(path)
    workbook = None

    try:
        workbook = load_workbook(
            path,
            read_only=True,
            data_only=False,
        )

        total_rows = 0

        for worksheet in workbook.worksheets:
            if worksheet.max_column > MAX_COLUMNS:
                raise ValueError("Spreadsheet contains too many columns")

            for row in worksheet.iter_rows(values_only=True):
                total_rows += 1

                if total_rows > MAX_XLSX_ROWS:
                    raise ValueError("Spreadsheet contains too many rows")

                for cell in row:
                    if isinstance(cell, str) and len(cell) > MAX_CELL_CHARS:
                        raise ValueError("Spreadsheet contains an oversized cell")

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or unsupported XLSX file") from exc
    finally:
        if workbook is not None:
            workbook.close()


def validate_pdf(path: Path) -> None:
    try:
        reader = PdfReader(str(path), strict=True)

        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported")

        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValueError("PDF contains too many pages")

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid PDF file") from exc


def validate_docx(path: Path) -> None:
    validate_office_archive(path)
    try:
        document = DocxDocument(str(path))
        if len(document.paragraphs) > 20_000:
            raise ValueError("DOCX contains too many paragraphs")
        if len(document.tables) > 100:
            raise ValueError("DOCX contains too many tables")

        total_rows = 0
        for table in document.tables:
            if len(table.columns) > MAX_COLUMNS:
                raise ValueError("DOCX table contains too many columns")
            for row in table.rows:
                total_rows += 1
                if total_rows > MAX_XLSX_ROWS:
                    raise ValueError("DOCX contains too many table rows")
                for cell in row.cells:
                    if len(cell.text) > MAX_CELL_CHARS:
                        raise ValueError("DOCX table contains an oversized cell")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or unsupported DOCX file") from exc


def validate_image(path: Path, extension: str) -> None:
    expected_formats = {
        ".png": {"PNG"},
        ".jpg": {"JPEG"},
        ".jpeg": {"JPEG"},
        ".webp": {"WEBP"},
    }

    try:
        with Image.open(path) as image:
            if image.format not in expected_formats[extension]:
                raise ValueError("Image content does not match its extension")
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                raise ValueError("Image dimensions exceed the allowed limit")
            image.verify()

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or unsupported image file") from exc


def validate_file(
    path: Path,
    extension: str,
    size_bytes: int,
) -> str:
    """Validate size and parse the file before storing it in B2."""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "File type is not supported")

    if size_bytes <= 0:
        raise HTTPException(400, "Uploaded file is empty")

    if size_bytes > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File exceeds the upload limit")

    try:
        if extension == ".txt":
            validate_txt(path)

        elif extension in {".csv", ".xlsx", ".xls"}:
            if size_bytes > MAX_TABULAR_BYTES:
                raise ValueError("CSV and XLSX files must not exceed 10 MB")

            if extension == ".csv":
                validate_csv(path)
            elif extension == ".xlsx":
                validate_xlsx(path)
            else:
                import pandas as pd

                frame = pd.read_excel(path, engine="xlrd", nrows=MAX_XLSX_ROWS + 1)
                if len(frame) > MAX_XLSX_ROWS or len(frame.columns) > MAX_COLUMNS:
                    raise ValueError("Spreadsheet contains too many rows or columns")

        elif extension == ".pdf":
            validate_pdf(path)

        elif extension == ".docx":
            if size_bytes > MAX_TABULAR_BYTES:
                raise ValueError("DOCX files must not exceed 10 MB")
            validate_docx(path)

        elif extension in {".png", ".jpg", ".jpeg", ".webp"}:
            if size_bytes > MAX_MEDIA_BYTES:
                raise ValueError("Image files must not exceed 10 MB")
            validate_image(path, extension)

    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    return CONTENT_TYPES[extension]


def get_owned_file(
    db: Session,
    file_id: uuid.UUID,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID | None,
    *,
    allow_pending_deletion: bool = False,
    workspace_scope: bool = False,
    ticket_id: uuid.UUID | None = None,
    ticket_conversation_id: uuid.UUID | None = None,
) -> FileRecord:
    """Retrieve an owned file in exactly one authorized scope."""
    if ticket_id is not None and ticket_conversation_id is not None:
        scope_filter = (FileRecord.ticket_id == ticket_id) & (
            FileRecord.ticket_conversation_id == ticket_conversation_id
        )
    else:
        scope_filter = (
            (
                FileRecord.conversation_id.is_(None)
                & (FileRecord.file_role == "workspace_document")
            )
            if workspace_scope
            else (FileRecord.conversation_id == conversation_id)
        )
    record = db.scalar(
        select(FileRecord).where(
            FileRecord.id == file_id,
            FileRecord.user_id == user_id,
            scope_filter,
        )
    )

    if record is None:
        raise HTTPException(404, "File not found")

    if record.deletion_status == "pending" and not allow_pending_deletion:
        raise HTTPException(
            status_code=409,
            detail="File deletion is pending; this operation is unavailable",
        )

    return record


def get_owned_ticket_conversation(
    db: Session,
    ticket_id: uuid.UUID,
    ticket_conversation_id: uuid.UUID,
    user_id: uuid.UUID,
) -> TicketConversation:
    conversation = db.scalar(
        select(TicketConversation).where(
            TicketConversation.id == ticket_conversation_id,
            TicketConversation.ticket_id == ticket_id,
            TicketConversation.user_id == user_id,
        )
    )
    if conversation is None:
        raise HTTPException(404, "Ticket conversation not found")
    ticket = db.scalar(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id,
            SupportTicket.user_id == user_id,
        )
    )
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    return conversation


def get_owned_conversation(
    db: Session,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Conversation:
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    return conversation


def enforce_conversation_attachment_limit(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    *,
    ticket_scope: bool = False,
) -> None:
    from app.services.usage_limits import effective_limits

    db.scalar(select(User.id).where(User.id == user_id).with_for_update())
    limits, unlimited = effective_limits(db, user_id)
    if unlimited:
        return
    query = select(func.count(FileRecord.id)).where(
        FileRecord.user_id == user_id,
        FileRecord.deletion_status == "active",
    )
    if ticket_scope:
        query = query.where(FileRecord.ticket_conversation_id == conversation_id)
    else:
        query = query.where(FileRecord.conversation_id == conversation_id)
    used = int(db.scalar(query) or 0)
    limit = limits["conversation_attachments"]
    if used >= limit:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "USAGE_LIMIT_REACHED",
                "metric": "conversation_attachments",
                "message": "This conversation has reached its attachment limit.",
                "used": used,
                "limit": limit,
                "remaining": 0,
                "timezone": "UTC",
            },
        )


@router.post(
    "",
    response_model=FileMetadataResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def upload_user_file(
    file: UploadFile = File(...),
    scope: str = Form("conversation"),
    conversation_id: uuid.UUID | None = Form(None),
    message_id: uuid.UUID | None = Form(None),
    ticket_id: uuid.UUID | None = Form(None),
    ticket_conversation_id: uuid.UUID | None = Form(None),
    ticket_message_id: uuid.UUID | None = Form(None),
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    if scope not in {"conversation", "workspace", "ticket"}:
        raise HTTPException(
            status_code=422,
            detail="scope must be 'conversation' or 'workspace'",
        )

    if scope == "workspace":
        if conversation_id is not None or message_id is not None:
            raise HTTPException(
                status_code=422,
                detail="Workspace uploads must not include conversation_id or message_id",
            )
    elif scope == "conversation":
        if conversation_id is None:
            raise HTTPException(
                status_code=422,
                detail="conversation_id is required for conversation uploads",
            )

        # Verify that the conversation belongs to the authenticated user.
        get_owned_conversation(db, conversation_id, user.id)
        enforce_conversation_attachment_limit(db, user.id, conversation_id)

        # Chat attachments are uploaded before the user message is created.
        # In that staged-upload flow, message_id is intentionally None and
        # chat_service associates the pending upload with the new message.
        # If a message_id is supplied explicitly, validate its conversation.
        if message_id is not None:
            message = db.scalar(
                select(Message).where(
                    Message.id == message_id,
                    Message.conversation_id == conversation_id,
                )
            )

            if message is None:
                raise HTTPException(
                    status_code=404,
                    detail="Message not found in the specified conversation",
                )

    if scope == "ticket":
        from app.services.usage_limits import effective_limits

        upload_limits, upload_unlimited = effective_limits(db, user.id)
        if not upload_unlimited and upload_limits["ticket_attachments_per_request"] < 1:
            raise HTTPException(
                429,
                detail={
                    "code": "USAGE_LIMIT_REACHED",
                    "metric": "ticket_attachments_per_request",
                    "message": "Ticket attachments are disabled by the current usage limits.",
                    "used": 0,
                    "limit": 0,
                    "remaining": 0,
                    "timezone": "UTC",
                },
            )
        if conversation_id is not None or message_id is not None:
            raise HTTPException(
                422, "Ticket uploads must not include global conversation identifiers"
            )
        if ticket_id is None or ticket_conversation_id is None:
            raise HTTPException(
                422, "ticket_id and ticket_conversation_id are required"
            )
        get_owned_ticket_conversation(db, ticket_id, ticket_conversation_id, user.id)
        enforce_conversation_attachment_limit(
            db, user.id, ticket_conversation_id, ticket_scope=True
        )
        if ticket_message_id is not None:
            message = db.scalar(
                select(TicketConversationMessage).where(
                    TicketConversationMessage.id == ticket_message_id,
                    TicketConversationMessage.conversation_id == ticket_conversation_id,
                )
            )
            if message is None:
                raise HTTPException(
                    404, "Ticket message not found in the specified conversation"
                )
    elif (
        ticket_id is not None
        or ticket_conversation_id is not None
        or ticket_message_id is not None
    ):
        raise HTTPException(422, "Ticket identifiers are only valid for ticket scope")

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="A filename is required",
        )

    original_filename = clean_filename(file.filename)
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="File type is not supported",
        )

    temp_path: Path | None = None
    object_key: str | None = None
    uploaded_to_b2 = False

    from app.services.usage_limits import effective_limits

    effective, unlimited = effective_limits(db, user.id)
    max_upload_bytes = (
        MAX_UPLOAD_BYTES
        if unlimited
        else min(MAX_UPLOAD_BYTES, effective["workspace_document_size_mb"] * MIB)
    )
    if max_upload_bytes <= 0:
        raise HTTPException(
            429, "File uploads are disabled by the current usage limits."
        )

    try:
        digest = hashlib.sha256()
        size_bytes = 0

        # Disk-backed temporary upload avoids buffering the entire file in memory.
        with tempfile.NamedTemporaryFile(delete=False) as temp:
            temp_path = Path(temp.name)

            while True:
                chunk = file.file.read(1024 * 1024)

                if not chunk:
                    break

                size_bytes += len(chunk)

                if size_bytes > max_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds the current {max_upload_bytes // MIB} MB upload limit",
                    )

                digest.update(chunk)
                temp.write(chunk)

        content_type = validate_file(
            temp_path,
            extension,
            size_bytes,
        )
        sha256 = digest.hexdigest()

        # Content screening happens before object storage and DB persistence.
        try:
            screening_result = screen_uploaded_file(temp_path, extension)
        except ContentRejectedError as exc:
            raise HTTPException(422, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except ContentScreeningUnavailableError as exc:
            logger.warning(
                "File content screening unavailable; rejecting upload: %s",
                exc,
                exc_info=True,
            )
            raise HTTPException(
                status_code=503,
                detail=str(exc),
            ) from exc
        except Exception as exc:
            logger.exception(
                "Unexpected file content screening failure; rejecting upload"
            )
            raise HTTPException(
                503,
                "File content screening failed unexpectedly. The upload was rejected; "
                "check backend logs and retry.",
            ) from exc

        file_id = uuid.uuid4()
        random_filename = f"{secrets.token_hex(16)}{extension}"

        object_key = build_object_key(
            str(user.id),
            (
                f"ticket-{ticket_id}/{ticket_conversation_id}"
                if scope == "ticket"
                else (str(conversation_id) if conversation_id else "workspace")
            ),
            str(file_id),
            random_filename,
        )

        if scope == "workspace":
            reserve_workspace_source_slot(db, user.id)

        with temp_path.open("rb") as stored_file:
            b2_upload_file(
                file_obj=stored_file,
                object_key=object_key,
                content_type=content_type,
                sha256=sha256,
            )

        uploaded_to_b2 = True

        record = FileRecord(
            id=file_id,
            user_id=user.id,
            conversation_id=conversation_id,
            message_id=message_id,
            ticket_id=ticket_id if scope == "ticket" else None,
            ticket_conversation_id=ticket_conversation_id
            if scope == "ticket"
            else None,
            ticket_message_id=ticket_message_id if scope == "ticket" else None,
            file_role=("workspace_document" if scope == "workspace" else "upload"),
            artifact_type=(
                "workspace_document" if scope == "workspace" else "source_data"
            ),
            original_filename=original_filename,
            storage_key=object_key,
            extension=extension,
            content_type=content_type,
            size_bytes=size_bytes,
            sha256=sha256,
            ingestion_status="pending",
            artifact_metadata={
                "content_screening": {
                    **screening_result,
                    "sha256": sha256,
                }
            },
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return serialize_file_record(record)

    except HTTPException:
        db.rollback()

        if uploaded_to_b2 and object_key:
            try:
                b2_delete_file(object_key)
            except Exception:
                logger.exception("Failed to clean up B2 object after upload failure")

        raise

    except Exception as exc:
        db.rollback()

        if uploaded_to_b2 and object_key:
            try:
                b2_delete_file(object_key)
            except Exception:
                logger.exception("Failed to clean up B2 object after database failure")

        logger.exception("File upload failed")
        raise HTTPException(
            status_code=502,
            detail="File upload could not be completed",
        ) from exc

    finally:
        file.file.close()

        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


class UrlIngestionRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    scope: str = Field(default="workspace", pattern="^(workspace|conversation)$")
    conversation_id: uuid.UUID | None = None


@router.post(
    "/ingest-url",
    response_model=FileMetadataResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def ingest_url_source(
    payload: UrlIngestionRequest,
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    """Fetch a public webpage and save its extracted text as a normal ingestible source file."""
    if payload.scope == "workspace":
        if payload.conversation_id is not None:
            raise HTTPException(
                422, "Workspace URL sources must not include conversation_id"
            )
        conversation_id = None
        file_role = "workspace_document"
        artifact_type = "workspace_document"
        object_scope = "workspace"
    else:
        if payload.conversation_id is None:
            raise HTTPException(
                422, "conversation_id is required for conversation URL sources"
            )
        get_owned_conversation(db, payload.conversation_id, user.id)
        enforce_conversation_attachment_limit(db, user.id, payload.conversation_id)
        conversation_id = payload.conversation_id
        file_role = "upload"
        artifact_type = "source_data"
        object_scope = str(conversation_id)

    try:
        try:
            fetched = fetch_public_document(payload.url)
            content = fetched["content"]
            extension = str(fetched["extension"])
            content_type = str(fetched["content_type"])
            filename = clean_filename(str(fetched["filename"]))
            source_metadata = {
                "source_type": "document_url",
                "source_url": str(fetched["url"]),
            }
        except ValueError as document_error:
            # Only a successful fetch with an unsupported document content type
            # should fall back to the HTML/plain-text page scraper. Security,
            # redirect, size, and network validation failures must remain errors.
            if not str(document_error).startswith("URL is not a supported document."):
                raise
            page = scrape_public_page(payload.url)
            content = (
                f"Title: {page['title']}\nURL: {page['url']}\n\n{page['content']}"
            ).encode("utf-8")
            extension = ".txt"
            content_type = "text/plain; charset=utf-8"
            filename = clean_filename(f"{page['title'][:180]}.txt")
            source_metadata = {
                "source_type": "webpage",
                "source_url": page["url"],
                "page_title": page["title"],
            }
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        logger.exception("URL source fetch failed")
        raise HTTPException(502, "Unable to fetch the supplied URL") from exc

    if not isinstance(content, bytes):
        raise HTTPException(
            502, "The fetched URL did not return a valid document payload"
        )
    from app.services.usage_limits import effective_limits

    effective, unlimited = effective_limits(db, user.id)
    max_upload_bytes = (
        MAX_UPLOAD_BYTES
        if unlimited
        else min(MAX_UPLOAD_BYTES, effective["workspace_document_size_mb"] * MIB)
    )
    if max_upload_bytes <= 0 or len(content) > max_upload_bytes:
        raise HTTPException(
            413,
            f"The fetched document exceeds the current {max_upload_bytes // MIB} MB ingestion limit",
        )
    with tempfile.NamedTemporaryFile(delete=False) as validation_file:
        validation_path = Path(validation_file.name)
        validation_file.write(content)
    try:
        content_type = validate_file(validation_path, extension, len(content))
    finally:
        validation_path.unlink(missing_ok=True)

    if payload.scope == "workspace":
        reserve_workspace_source_slot(db, user.id)

    digest = hashlib.sha256(content).hexdigest()
    file_id = uuid.uuid4()
    random_filename = f"{secrets.token_hex(16)}{extension}"
    object_key = build_object_key(
        str(user.id), object_scope, str(file_id), random_filename
    )
    uploaded = False
    try:
        b2_upload_file(
            file_obj=BytesIO(content),
            object_key=object_key,
            content_type=content_type,
            sha256=digest,
        )
        uploaded = True
        record = FileRecord(
            id=file_id,
            user_id=user.id,
            conversation_id=conversation_id,
            file_role=file_role,
            created_by_type="user",
            artifact_type=artifact_type,
            artifact_metadata={
                **source_metadata,
                "ingestion": {"stage": "queued", "progress": 0, "error": None},
            },
            original_filename=filename,
            storage_key=object_key,
            extension=extension,
            content_type=content_type,
            size_bytes=len(content),
            sha256=digest,
            ingestion_status="pending",
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        try:
            record.ingestion_status = "processing"
            record.last_ingestion_heartbeat = datetime.now(timezone.utc)
            db.commit()
            ingest_document.apply_async(
                args=[str(record.id), str(user.id)], task_id=f"ingest-{record.id}"
            )
        except Exception as queue_exc:
            db.rollback()
            failed_record = db.get(FileRecord, record.id)
            if failed_record is not None:
                failed_record.ingestion_status = "failed"
                metadata = dict(failed_record.artifact_metadata or {})
                metadata["ingestion"] = {
                    "stage": "failed",
                    "progress": 0,
                    "error": "Document worker is unavailable. Please retry.",
                }
                failed_record.artifact_metadata = metadata
                db.commit()
            raise RuntimeError("Document worker is unavailable") from queue_exc
        db.refresh(record)
        return serialize_file_record(record)
    except Exception as exc:
        db.rollback()
        if uploaded:
            try:
                b2_delete_file(object_key)
            except Exception:
                logger.exception("Failed to clean up webpage source object")
        logger.exception("Could not persist webpage source")
        raise HTTPException(
            502, "Could not save the webpage as a document source"
        ) from exc


@router.get("", response_model=list[FileMetadataResponse])
def list_user_files(
    conversation_id: uuid.UUID | None = Query(None),
    ticket_id: uuid.UUID | None = Query(None),
    ticket_conversation_id: uuid.UUID | None = Query(None),
    scope: str = Query("conversation"),
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    if scope == "ticket":
        if (
            ticket_id is None
            or ticket_conversation_id is None
            or conversation_id is not None
        ):
            raise HTTPException(
                422,
                "ticket_id and ticket_conversation_id are required for ticket scope",
            )
        get_owned_ticket_conversation(db, ticket_id, ticket_conversation_id, user.id)
        scope_filter = (FileRecord.ticket_id == ticket_id) & (
            FileRecord.ticket_conversation_id == ticket_conversation_id
        )
    elif scope == "workspace":
        if (
            conversation_id is not None
            or ticket_id is not None
            or ticket_conversation_id is not None
        ):
            raise HTTPException(
                422,
                "workspace scope must not include conversation or ticket identifiers",
            )
        scope_filter = (
            FileRecord.conversation_id.is_(None)
            & FileRecord.ticket_conversation_id.is_(None)
            & (FileRecord.file_role == "workspace_document")
        )
    elif scope == "conversation":
        if conversation_id is None:
            raise HTTPException(
                422, "conversation_id is required for conversation scope"
            )
        get_owned_conversation(db, conversation_id, user.id)
        scope_filter = FileRecord.conversation_id == conversation_id
    else:
        raise HTTPException(
            422, "scope must be 'conversation', 'workspace', or 'ticket'"
        )

    statement = (
        select(FileRecord)
        .where(
            FileRecord.user_id == user.id,
            scope_filter,
            FileRecord.deletion_status == "active",
        )
        .order_by(FileRecord.created_at.desc())
        .with_for_update()
    )

    records = db.scalars(statement).all()
    now = datetime.now(timezone.utc)
    recovered = False
    for record in records:
        if record.ingestion_status != "processing":
            continue
        # Legacy rows may not have a heartbeat until their next ingestion run.
        last_activity = record.last_ingestion_heartbeat or record.updated_at
        if last_activity is None:
            continue
        if last_activity.tzinfo is None:
            last_activity = last_activity.replace(tzinfo=timezone.utc)
        if now - last_activity <= timedelta(minutes=60):
            continue

        # Recover worker-loss cases automatically when the owner opens the
        # knowledge list. A fresh progress update prevents duplicate requeues.
        record.ingestion_status = "processing"
        record.last_ingestion_heartbeat = now
        metadata = dict(record.artifact_metadata or {})
        metadata["ingestion"] = {
            "stage": "retry_queued",
            "progress": 0,
            "error": "Previous ingestion attempt stopped responding. Retrying.",
        }
        record.artifact_metadata = metadata
        try:
            ingest_document.apply_async(
                args=[str(record.id), str(user.id)],
                task_id=f"ingest-recovery-{record.id}-{int(now.timestamp())}",
            )
            recovered = True
        except Exception:
            record.ingestion_status = "failed"
            metadata["ingestion"] = {
                "stage": "failed",
                "progress": 0,
                "error": "Document worker is unavailable. Please retry.",
            }
            record.artifact_metadata = metadata
            logger.exception("Could not recover stale ingestion for file %s", record.id)
    if recovered or records:
        db.commit()
        for record in records:
            db.refresh(record)

    return [serialize_file_record(record) for record in records]


@router.get(
    "/{file_id}",
    response_model=FileMetadataResponse,
)
def get_user_file(
    file_id: uuid.UUID,
    conversation_id: uuid.UUID | None = Query(None),
    ticket_id: uuid.UUID | None = Query(None),
    ticket_conversation_id: uuid.UUID | None = Query(None),
    scope: str = Query("conversation"),
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    workspace_scope = scope == "workspace"
    if scope == "ticket":
        if ticket_id is None or ticket_conversation_id is None:
            raise HTTPException(
                422, "ticket_id and ticket_conversation_id are required"
            )
        get_owned_ticket_conversation(db, ticket_id, ticket_conversation_id, user.id)
        record = get_owned_file(
            db,
            file_id,
            user.id,
            None,
            ticket_id=ticket_id,
            ticket_conversation_id=ticket_conversation_id,
        )
    elif workspace_scope:
        if conversation_id is not None:
            raise HTTPException(422, "workspace scope must not include conversation_id")
    else:
        if scope != "conversation" or conversation_id is None:
            raise HTTPException(
                422, "conversation_id is required for conversation scope"
            )
        get_owned_conversation(db, conversation_id, user.id)

    if scope != "ticket":
        record = get_owned_file(
            db, file_id, user.id, conversation_id, workspace_scope=workspace_scope
        )
    return serialize_file_record(record)


@router.post(
    "/{file_id}/ingest",
    response_model=FileIngestionResponse,
    dependencies=[Depends(require_csrf)],
)
def ingest_user_file(
    file_id: uuid.UUID,
    conversation_id: uuid.UUID | None = Query(None),
    ticket_id: uuid.UUID | None = Query(None),
    ticket_conversation_id: uuid.UUID | None = Query(None),
    scope: str = Query("conversation"),
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    workspace_scope = scope == "workspace"
    if scope == "ticket":
        if (
            ticket_id is None
            or ticket_conversation_id is None
            or conversation_id is not None
        ):
            raise HTTPException(
                422, "ticket_id and ticket_conversation_id are required"
            )
        get_owned_ticket_conversation(db, ticket_id, ticket_conversation_id, user.id)
        record = get_owned_file(
            db,
            file_id,
            user.id,
            None,
            ticket_id=ticket_id,
            ticket_conversation_id=ticket_conversation_id,
        )
    elif workspace_scope:
        if conversation_id is not None:
            raise HTTPException(422, "workspace scope must not include conversation_id")
    else:
        if scope != "conversation" or conversation_id is None:
            raise HTTPException(
                422, "conversation_id is required for conversation scope"
            )
        get_owned_conversation(db, conversation_id, user.id)

    if scope != "ticket":
        record = get_owned_file(
            db, file_id, user.id, conversation_id, workspace_scope=workspace_scope
        )

    if record.extension.lower() not in SUPPORTED_INGESTION_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="This file type is not supported for ingestion",
        )

    if record.ingestion_status == "completed":
        return FileIngestionResponse(
            file_id=record.id,
            ingestion_status="completed",
            chunks_indexed=0,
        )
    if record.ingestion_status == "processing":
        # Use the worker heartbeat, not updated_at (which unrelated record
        # changes can refresh). Fall back for pre-migration rows.
        # datetime/timedelta/timezone are imported at module scope.

        last_activity = record.last_ingestion_heartbeat or record.updated_at
        if last_activity is not None and last_activity.tzinfo is None:
            last_activity = last_activity.replace(tzinfo=timezone.utc)
        stale = last_activity is not None and datetime.now(
            timezone.utc
        ) - last_activity > timedelta(minutes=60)
        if not stale:
            return FileIngestionResponse(
                file_id=record.id,
                ingestion_status="processing",
                chunks_indexed=0,
            )
        record.ingestion_status = "pending"
        record.last_ingestion_heartbeat = None
        stale_metadata = dict(record.artifact_metadata or {})
        stale_metadata["ingestion"] = {
            "stage": "retry_queued",
            "progress": 0,
            "error": "Previous ingestion attempt stopped responding. Retrying.",
        }
        record.artifact_metadata = stale_metadata
        db.commit()

    record.ingestion_status = "processing"
    record.last_ingestion_heartbeat = datetime.now(timezone.utc)
    metadata = dict(record.artifact_metadata or {})
    metadata["ingestion"] = {
        "stage": "queued",
        "progress": 0,
        "error": None,
    }
    record.artifact_metadata = metadata
    db.commit()
    try:
        ingest_document.apply_async(
            args=[str(record.id), str(user.id)],
            task_id=f"ingest-{record.id}",
        )
    except Exception as exc:
        db.rollback()
        current = db.get(FileRecord, record.id)
        if current is not None:
            current.ingestion_status = "failed"
            metadata = dict(current.artifact_metadata or {})
            metadata["ingestion"] = {
                "stage": "failed",
                "progress": int((metadata.get("ingestion") or {}).get("progress", 0)),
                "error": "Document worker is unavailable. Please retry.",
            }
            current.artifact_metadata = metadata
            db.commit()
        logger.exception("Could not enqueue document ingestion")
        raise HTTPException(503, "Document worker is unavailable") from exc

    return FileIngestionResponse(
        file_id=record.id,
        ingestion_status="processing",
        chunks_indexed=0,
    )


@router.get(
    "/{file_id}/extraction",
    response_model=FileExtractionResponse,
)
def get_file_extraction(
    file_id: uuid.UUID,
    conversation_id: uuid.UUID | None = Query(None),
    ticket_id: uuid.UUID | None = Query(None),
    ticket_conversation_id: uuid.UUID | None = Query(None),
    scope: str = Query("conversation"),
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    """Return conversation-scoped extraction status and bounded text."""

    workspace_scope = scope == "workspace"
    if scope == "ticket":
        if ticket_id is None or ticket_conversation_id is None:
            raise HTTPException(
                422, "ticket_id and ticket_conversation_id are required"
            )
        get_owned_ticket_conversation(db, ticket_id, ticket_conversation_id, user.id)
        record = get_owned_file(
            db,
            file_id,
            user.id,
            None,
            ticket_id=ticket_id,
            ticket_conversation_id=ticket_conversation_id,
        )
    elif workspace_scope:
        if conversation_id is not None:
            raise HTTPException(422, "workspace scope must not include conversation_id")
    else:
        if scope != "conversation" or conversation_id is None:
            raise HTTPException(
                422, "conversation_id is required for conversation scope"
            )
        get_owned_conversation(db, conversation_id, user.id)

    if scope != "ticket":
        record = get_owned_file(
            db, file_id, user.id, conversation_id, workspace_scope=workspace_scope
        )

    extraction = db.scalar(
        select(FileExtraction).where(
            FileExtraction.file_id == record.id,
            FileExtraction.user_id == user.id,
        )
    )

    if extraction is None:
        return FileExtractionResponse(
            file_id=record.id,
            status="not_started",
            extraction_type=None,
            provider=None,
            model_name=None,
            extracted_text=None,
            truncated=False,
            error_message=None,
        )

    text = extraction.extracted_text or ""
    limit = 20_000

    return FileExtractionResponse(
        file_id=record.id,
        status=extraction.status,
        extraction_type=extraction.extraction_type,
        provider=extraction.provider,
        model_name=extraction.model_name,
        extracted_text=text[:limit] if text else None,
        truncated=len(text) > limit,
        error_message=extraction.error_message,
    )


@router.get("/{file_id}/download")
def download_user_file(
    file_id: uuid.UUID,
    conversation_id: uuid.UUID | None = Query(None),
    ticket_id: uuid.UUID | None = Query(None),
    ticket_conversation_id: uuid.UUID | None = Query(None),
    scope: str = Query("conversation"),
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    workspace_scope = scope == "workspace"
    if scope == "ticket":
        if ticket_id is None or ticket_conversation_id is None:
            raise HTTPException(
                422, "ticket_id and ticket_conversation_id are required"
            )
        get_owned_ticket_conversation(db, ticket_id, ticket_conversation_id, user.id)
        record = get_owned_file(
            db,
            file_id,
            user.id,
            None,
            ticket_id=ticket_id,
            ticket_conversation_id=ticket_conversation_id,
        )
    elif workspace_scope:
        if conversation_id is not None:
            raise HTTPException(422, "workspace scope must not include conversation_id")
    else:
        if scope != "conversation" or conversation_id is None:
            raise HTTPException(
                422, "conversation_id is required for conversation scope"
            )
        get_owned_conversation(db, conversation_id, user.id)

    if scope != "ticket":
        record = get_owned_file(
            db, file_id, user.id, conversation_id, workspace_scope=workspace_scope
        )

    try:
        response = get_file_object(record.storage_key)
        body = response["Body"]
    except Exception as exc:
        logger.exception("Failed to retrieve file from B2")
        raise HTTPException(
            status_code=502,
            detail="File could not be retrieved",
        ) from exc

    safe_filename = quote(record.original_filename, safe="")
    ascii_filename = (
        re.sub(r"[^A-Za-z0-9._ -]", "_", record.original_filename).strip(" .")
        or "download"
    )
    ascii_filename = ascii_filename.replace('"', "_")

    def stream():
        try:
            while True:
                chunk = body.read(1024 * 1024)

                if not chunk:
                    break

                yield chunk
        finally:
            body.close()

    return StreamingResponse(
        stream(),
        media_type=record.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"{ascii_filename}\"; filename*=UTF-8''{safe_filename}"
            ),
            "X-Content-Type-Options": "nosniff",
            "Content-Length": str(response["ContentLength"]),
        },
    )


@router.delete(
    "/{file_id}",
    response_model=FileDeleteResponse,
    dependencies=[Depends(require_csrf)],
)
def delete_user_file(
    file_id: uuid.UUID,
    conversation_id: uuid.UUID | None = Query(None),
    ticket_id: uuid.UUID | None = Query(None),
    ticket_conversation_id: uuid.UUID | None = Query(None),
    scope: str = Query("conversation"),
    user: User = Depends(get_current_workspace_user),
    db: Session = Depends(get_db),
):
    # Validate conversation ownership first.
    workspace_scope = scope == "workspace"
    if scope == "ticket":
        if ticket_id is None or ticket_conversation_id is None:
            raise HTTPException(
                422, "ticket_id and ticket_conversation_id are required"
            )
        get_owned_ticket_conversation(db, ticket_id, ticket_conversation_id, user.id)
    elif workspace_scope:
        if conversation_id is not None:
            raise HTTPException(422, "workspace scope must not include conversation_id")
    else:
        if scope != "conversation" or conversation_id is None:
            raise HTTPException(
                422, "conversation_id is required for conversation scope"
            )
        get_owned_conversation(db, conversation_id, user.id)

    # Allow retries for files already marked pending.
    if scope == "ticket":
        record = get_owned_file(
            db,
            file_id,
            user.id,
            None,
            allow_pending_deletion=True,
            ticket_id=ticket_id,
            ticket_conversation_id=ticket_conversation_id,
        )
    else:
        record = get_owned_file(
            db,
            file_id,
            user.id,
            conversation_id,
            allow_pending_deletion=True,
            workspace_scope=workspace_scope,
        )

    file_id_value = record.id
    object_key = record.storage_key

    # Persist deletion intent before touching external systems.
    if record.deletion_status != "pending":
        record.deletion_status = "pending"

        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.exception("Failed to mark file deletion as pending")
            raise HTTPException(
                status_code=500,
                detail="Could not start file deletion",
            ) from exc

    # Each cleanup step is retryable.
    try:
        delete_file_vectors(file_id_value)
    except Exception as exc:
        logger.exception("Failed to delete file vectors")
        raise HTTPException(
            status_code=502,
            detail="File vectors could not be deleted; retry deletion",
        ) from exc

    try:
        b2_delete_file(object_key)
    except Exception as exc:
        logger.exception("Failed to delete file from B2")
        raise HTTPException(
            status_code=502,
            detail="File could not be deleted from storage; retry deletion",
        ) from exc

    try:
        db.delete(record)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("External file cleanup succeeded, but database cleanup failed")
        raise HTTPException(
            status_code=500,
            detail=(
                "External cleanup succeeded, but metadata cleanup "
                "failed; retry deletion"
            ),
        ) from exc

    return FileDeleteResponse(
        message="File deleted successfully",
        file_id=file_id_value,
    )
