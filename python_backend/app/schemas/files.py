import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FileMetadataResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    original_filename: str
    extension: str
    content_type: str
    size_bytes: int
    sha256: str
    ingestion_status: str
    created_at: datetime
    updated_at: datetime


class FileDeleteResponse(BaseModel):
    message: str
    file_id: uuid.UUID


class FileIngestionResponse(BaseModel):
    file_id: uuid.UUID
    ingestion_status: str
    chunks_indexed: int


class FileExtractionResponse(BaseModel):
    file_id: uuid.UUID
    status: str
    extraction_type: str | None = None
    provider: str | None = None
    model_name: str | None = None
    extracted_text: str | None = None
    truncated: bool = False
    error_message: str | None = None
