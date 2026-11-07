import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FileMetadataResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    ticket_id: uuid.UUID | None = None
    ticket_conversation_id: uuid.UUID | None = None
    ticket_message_id: uuid.UUID | None = None
    original_filename: str
    extension: str
    content_type: str
    size_bytes: int
    sha256: str
    file_role: str = "upload"
    created_by_type: str = "user"
    artifact_type: str = "source_data"
    message_id: uuid.UUID | None = None
    download_url: str | None = None
    metadata: dict = Field(default_factory=dict, validation_alias="artifact_metadata")
    ingestion_status: str
    ingestion_progress: int = 0
    ingestion_stage: str = "queued"
    ingestion_error: str | None = None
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
