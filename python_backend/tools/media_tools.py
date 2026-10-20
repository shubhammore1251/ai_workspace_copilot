"""Owner-scoped access to extracted image descriptions and audio transcripts."""
import uuid
from sqlalchemy import select
from langchain_core.tools import StructuredTool
from app.models.file_extraction import FileExtraction
from app.models.file_record import FileRecord


def get_extracted_media_text(db, user_id, file_id: str) -> dict:
    try:
        parsed_id = uuid.UUID(file_id)
    except (ValueError, TypeError) as exc:
        raise ValueError("file_id must be a valid UUID") from exc
    file_record = db.scalar(select(FileRecord).where(
        FileRecord.id == parsed_id,
        FileRecord.user_id == user_id,
        FileRecord.deletion_status == "active",
    ))
    if file_record is None:
        raise ValueError("File not found")
    if file_record.extension not in {".png", ".jpg", ".jpeg", ".webp", ".wav", ".mp3", ".m4a", ".ogg", ".flac"}:
        raise ValueError("The selected file is not image or audio media")
    extraction = db.scalar(select(FileExtraction).where(
        FileExtraction.file_id == parsed_id,
        FileExtraction.user_id == user_id,
        FileExtraction.status == "completed",
    ))
    if extraction is None or not extraction.extracted_text:
        raise ValueError("Media extraction is not complete; run file ingestion first")
    return {
        "file_id": str(parsed_id),
        "filename": file_record.original_filename,
        "media_type": extraction.extraction_type,
        "model": extraction.model_name,
        "text": extraction.extracted_text[:20_000],
    }


def build_media_tools(db, user_id):
    def _read(file_id: str) -> dict:
        return get_extracted_media_text(db, user_id, file_id)
    return [StructuredTool.from_function(
        func=_read,
        name="read_extracted_media_text",
        description="Read the stored, completed OpenAI image extraction or audio transcript for one of the user's uploaded media files. Requires a file UUID.",
    )]
