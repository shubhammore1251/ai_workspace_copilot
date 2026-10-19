
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

import boto3
from botocore.config import Config

from app.core.config import settings


def _validate_configuration() -> None:
    required = {
        "B2_KEY_ID": settings.b2_key_id,
        "B2_APPLICATION_KEY": settings.b2_application_key,
        "B2_BUCKET_NAME": settings.b2_bucket_name,
        "B2_ENDPOINT_URL": settings.b2_endpoint_url,
        "B2_REGION": settings.b2_region,
    }

    missing = [key for key, value in required.items() if not value]
    if missing:
        raise RuntimeError(
            f"Missing Backblaze configuration: {', '.join(missing)}"
        )


@lru_cache(maxsize=1)
def get_b2_client():
    _validate_configuration()

    return boto3.client(
        "s3",
        endpoint_url=settings.b2_endpoint_url,
        region_name=settings.b2_region,
        aws_access_key_id=settings.b2_key_id,
        aws_secret_access_key=settings.b2_application_key,
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


def build_object_key(user_id: str, filename: str) -> str:
    """Create an object key using a server-generated filename."""
    prefix = settings.b2_file_prefix.strip("/")
    parts = [part for part in (prefix, user_id, filename) if part]
    return "/".join(parts)


def upload_file(
    file_obj: BinaryIO,
    object_key: str,
    content_type: str,
    sha256: str,
) -> None:
    get_b2_client().upload_fileobj(
        file_obj,
        settings.b2_bucket_name,
        object_key,
        ExtraArgs={
            "ContentType": content_type,
            "Metadata": {"sha256": sha256},
        },
    )


def get_file_object(object_key: str):
    return get_b2_client().get_object(
        Bucket=settings.b2_bucket_name,
        Key=object_key,
    )


def delete_file(object_key: str) -> None:
    get_b2_client().delete_object(
        Bucket=settings.b2_bucket_name,
        Key=object_key,
    )


def download_file(object_key: str, destination: str | Path) -> None:
    """Download an object for backend-side processing."""
    get_b2_client().download_file(
        settings.b2_bucket_name,
        object_key,
        str(destination),
    )
