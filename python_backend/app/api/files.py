
import asyncio
import csv
import hashlib
import logging
import os
import re
import tempfile
import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader
from mutagen import File as MutagenFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models.file_record import FileRecord
from app.models.user import User
from app.schemas.files import FileDeleteResponse, FileMetadataResponse
from app.services.b2_storage import (
    build_object_key,
    delete_file as b2_delete_file,
    get_file_object,
    upload_file as b2_upload_file,
)

from app.schemas.files import FileIngestionResponse
from app.services.document_ingestion import ingest_file, delete_file_vectors

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/files", tags=["Files"])

# Upload limits
MIB = 1024 * 1024
MAX_UPLOAD_BYTES = 20 * MIB
MAX_TABULAR_BYTES = 10 * MIB
MAX_MEDIA_BYTES = 10 * MIB

MAX_CSV_ROWS = 10_000
MAX_XLSX_ROWS = 10_000
MAX_COLUMNS = 50
MAX_CELL_CHARS = 5_000
MAX_PDF_PAGES = 100
MAX_AUDIO_SECONDS = 300

ALLOWED_EXTENSIONS = {
    ".csv",
    ".xlsx",
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".wav",
    ".mp3",
    ".m4a",
    ".ogg",
    ".flac",
}

SUPPORTED_INGESTION_EXTENSIONS = {
    ".pdf",
    ".csv",
    ".xlsx",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".wav",
    ".mp3",
    ".m4a",
    ".ogg",
    ".flac",
}

CONTENT_TYPES = {
    ".csv": "text/csv",
    ".xlsx": (
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    ),
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
}


def clean_filename(filename: str) -> str:
    """Keep a safe display filename; never use it as the B2 object key."""
    filename = filename.replace("\\", "/").split("/")[-1]
    filename = re.sub(r"[\x00-\x1f\x7f]", "", filename).strip()

    if not filename or filename in {".", ".."}:
        raise HTTPException(400, "Invalid filename")

    if len(filename) > 255:
        raise HTTPException(400, "Filename is too long")

    return filename


def validate_csv(path: Path) -> None:
    rows = 0

    try:
        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as csv_file:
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


def validate_xlsx(path: Path) -> None:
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
                raise ValueError(
                    "Spreadsheet contains too many columns"
                )

            for row in worksheet.iter_rows(values_only=True):
                total_rows += 1

                if total_rows > MAX_XLSX_ROWS:
                    raise ValueError(
                        "Spreadsheet contains too many rows"
                    )

                for cell in row:
                    if isinstance(cell, str) and len(cell) > MAX_CELL_CHARS:
                        raise ValueError(
                            "Spreadsheet contains an oversized cell"
                        )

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
                raise ValueError(
                    "Image content does not match its extension"
                )
            image.verify()

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or unsupported image file") from exc


def validate_audio(path: Path) -> None:
    try:
        audio = MutagenFile(str(path))

        if audio is None or audio.info is None:
            raise ValueError("Invalid or unsupported audio file")

        duration = getattr(audio.info, "length", None)

        if duration is None or duration <= 0:
            raise ValueError("Could not determine audio duration")

        if duration > MAX_AUDIO_SECONDS:
            raise ValueError("Audio exceeds the 5-minute limit")

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or unsupported audio file") from exc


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
        if extension in {".csv", ".xlsx"}:
            if size_bytes > MAX_TABULAR_BYTES:
                raise ValueError(
                    "CSV and XLSX files must not exceed 10 MB"
                )

            if extension == ".csv":
                validate_csv(path)
            else:
                validate_xlsx(path)

        elif extension == ".pdf":
            validate_pdf(path)

        elif extension in {".png", ".jpg", ".jpeg", ".webp"}:
            if size_bytes > MAX_MEDIA_BYTES:
                raise ValueError("Image files must not exceed 10 MB")
            validate_image(path, extension)

        elif extension in {
            ".wav", ".mp3", ".m4a", ".ogg", ".flac"
        }:
            if size_bytes > MAX_MEDIA_BYTES:
                raise ValueError("Audio files must not exceed 10 MB")
            validate_audio(path)

    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    return CONTENT_TYPES[extension]

def get_owned_file(
    db: Session,
    file_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    allow_pending_deletion: bool = False,
) -> FileRecord:
    """Retrieve a user's file and reject pending deletions by default."""
    record = db.scalar(
        select(FileRecord).where(
            FileRecord.id == file_id,
            FileRecord.user_id == user_id,
        )
    )

    if record is None:
        raise HTTPException(404, "File not found")

    if (
        record.deletion_status == "pending"
        and not allow_pending_deletion
    ):
        raise HTTPException(
            status_code=409,
            detail="File deletion is pending; this operation is unavailable",
        )

    return record



@router.post(
    "",
    response_model=FileMetadataResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def upload_user_file(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(400, "A filename is required")

    original_filename = clean_filename(file.filename)
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "File type is not supported")

    temp_path = None
    object_key = None
    uploaded_to_b2 = False

    try:
        digest = hashlib.sha256()
        size_bytes = 0

        # Disk-backed temporary upload avoids buffering the whole file
        # in application memory.
        with tempfile.NamedTemporaryFile(delete=False) as temp:
            temp_path = Path(temp.name)

            while True:
                chunk = file.file.read(1024 * 1024)

                if not chunk:
                    break

                size_bytes += len(chunk)

                if size_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        413, "File exceeds the upload limit"
                    )

                digest.update(chunk)
                temp.write(chunk)

        content_type = validate_file(
            temp_path,
            extension,
            size_bytes,
        )
        sha256 = digest.hexdigest()

        # The original user-supplied filename never becomes an object key.
        object_key = build_object_key(
            str(user.id),
            f"{uuid.uuid4()}{extension}",
        )

        with temp_path.open("rb") as stored_file:
            b2_upload_file(
                file_obj=stored_file,
                object_key=object_key,
                content_type=content_type,
                sha256=sha256,
            )

        uploaded_to_b2 = True

        record = FileRecord(
            user_id=user.id,
            original_filename=original_filename,
            storage_key=object_key,
            extension=extension,
            content_type=content_type,
            size_bytes=size_bytes,
            sha256=sha256,
            ingestion_status="pending",
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return record

    except HTTPException:
        db.rollback()

        if uploaded_to_b2 and object_key:
            try:
                b2_delete_file(object_key)
            except Exception:
                logger.exception(
                    "Failed to clean up B2 object after upload failure"
                )
        raise

    except Exception as exc:
        db.rollback()

        if uploaded_to_b2 and object_key:
            try:
                b2_delete_file(object_key)
            except Exception:
                logger.exception(
                    "Failed to clean up B2 object after database failure"
                )

        logger.exception("File upload failed")
        raise HTTPException(
            502, "File upload could not be completed"
        ) from exc

    finally:
        file.file.close()

        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@router.get("", response_model=list[FileMetadataResponse])
def list_user_files(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    statement = (
    select(FileRecord)
    .where(
        FileRecord.user_id == user.id,
        FileRecord.deletion_status == "active",
    )
        .order_by(FileRecord.created_at.desc())
    )

    return list(db.scalars(statement).all())


@router.get(
    "/{file_id}",
    response_model=FileMetadataResponse,
)
def get_user_file(
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_owned_file(db, file_id, user.id)



@router.post(
    "/{file_id}/ingest",
    response_model=FileIngestionResponse,
    dependencies=[Depends(require_csrf)],
)
def ingest_user_file(
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = get_owned_file(db, file_id, user.id)

    if record.extension.lower() not in SUPPORTED_INGESTION_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="This file type is not supported for ingestion",
        )

    try:
        chunks_indexed = ingest_file(db, record)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("File ingestion request failed")
        raise HTTPException(
            status_code=502,
            detail="Document ingestion failed",
        ) from exc

    return FileIngestionResponse(
        file_id=record.id,
        ingestion_status=record.ingestion_status,
        chunks_indexed=chunks_indexed,
    )



@router.get("/{file_id}/download")
def download_user_file(
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = get_owned_file(db, file_id, user.id)

    try:
        response = get_file_object(record.storage_key)
        body = response["Body"]
    except Exception as exc:
        logger.exception("Failed to retrieve file from B2")
        raise HTTPException(
            502, "File could not be retrieved"
        ) from exc

    safe_filename = quote(record.original_filename, safe="")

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
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": (
                f"attachment; filename*=UTF-8''{safe_filename}"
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
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Allow retries for files already marked pending.
    record = get_owned_file(
        db,
        file_id,
        user.id,
        allow_pending_deletion=True,
    )

    file_id_value = record.id
    object_key = record.storage_key

    # Persist the deletion intent before touching external systems.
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

    # Each step is retryable. If a step fails, keep the pending record.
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
        logger.exception(
            "External file cleanup succeeded, but database cleanup failed"
        )
        raise HTTPException(
            status_code=500,
            detail="External cleanup succeeded, but metadata cleanup failed; retry deletion",
        ) from exc

    return FileDeleteResponse(
        message="File deleted successfully",
        file_id=file_id_value,
    )
