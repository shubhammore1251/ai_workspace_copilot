import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FileMetadataResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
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
