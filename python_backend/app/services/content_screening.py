"""Fail-closed moderation gate for text and image document ingestion."""

import base64
import mimetypes
from pathlib import Path

from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
)

from app.core.config import settings

MODERATION_MODEL = "omni-moderation-latest"
IMAGE_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
MAX_MODERATION_TEXT_CHARS = 20_000
MAX_SCREENING_TEXT_CHARS = 500_000


class ContentRejectedError(ValueError):
    """Raised when a file is flagged by the configured content moderation model."""


class ContentScreeningUnavailableError(RuntimeError):
    """Raised when the moderation provider cannot complete a screening request."""


def _client() -> OpenAI:
    if not settings.openai_api_key.strip():
        raise RuntimeError("OpenAI API key is required for file content screening")
    return OpenAI(api_key=settings.openai_api_key, timeout=45, max_retries=1)


def _moderate(inputs: list[dict]) -> None:
    try:
        response = _client().moderations.create(
            model=MODERATION_MODEL,
            input=inputs,
        )
    except PermissionDeniedError as exc:
        raise ContentScreeningUnavailableError(
            "OpenAI denied access to the moderation endpoint. Verify that the "
            "configured API key belongs to the intended project and that the "
            "project has access to the moderation API."
        ) from exc
    except AuthenticationError as exc:
        raise ContentScreeningUnavailableError(
            "OpenAI rejected the configured API credentials for content screening."
        ) from exc
    except RateLimitError as exc:
        raise ContentScreeningUnavailableError(
            "OpenAI content screening is temporarily rate limited. Please retry."
        ) from exc
    except APIConnectionError as exc:
        raise ContentScreeningUnavailableError(
            "OpenAI content screening could not be reached. Please retry."
        ) from exc
    except APIStatusError as exc:
        raise ContentScreeningUnavailableError(
            f"OpenAI content screening returned HTTP {exc.status_code}. "
            "Check the OpenAI project, model access, and service status."
        ) from exc
    for result in response.results:
        if result.flagged:
            categories = getattr(result, "categories", None)
            category_names = [
                name for name, flagged in (categories or {}).items() if flagged
            ]
            # Keep the API-facing message generic; never expose raw moderation details.
            raise ContentRejectedError(
                "This file contains content that is not allowed in the workspace."
            )


def screen_text(text: str) -> None:
    """Screen extracted document text in bounded chunks; fail closed on API errors."""
    normalized = (text or "").strip()
    if not normalized:
        return
    if len(normalized) > MAX_SCREENING_TEXT_CHARS:
        raise ValueError("Extracted document text exceeds the content-screening limit.")
    inputs = [
        {"type": "text", "text": normalized[start : start + MAX_MODERATION_TEXT_CHARS]}
        for start in range(0, len(normalized), MAX_MODERATION_TEXT_CHARS)
    ]
    _moderate(inputs)


def screen_image(path: Path, extension: str) -> None:
    """Screen image pixels before vision extraction or vector indexing."""
    mime_type = IMAGE_MIME_TYPES.get(extension.lower())
    if mime_type is None:
        raise ValueError("Unsupported image format for content screening")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    data_url = f"data:{mime_type};base64,{encoded}"
    _moderate([{"type": "image_url", "image_url": {"url": data_url}}])


def screen_uploaded_file(path: Path, extension: str) -> dict:
    """Inspect a validated upload before it is stored in B2 or recorded in the DB."""
    if extension.lower() in IMAGE_MIME_TYPES:
        screen_image(path, extension)
        return {"status": "passed", "model": MODERATION_MODEL, "modality": "image"}

    # Import lazily to avoid a module cycle: document_ingestion also uses this gate.
    from app.services.document_ingestion import extract_sections

    sections = extract_sections(path, extension)
    text = "\n\n".join(section.get("text", "") for section in sections).strip()
    if not text:
        raise ValueError(
            "This document has no extractable text. Scanned or image-only PDFs are not supported yet."
        )
    screen_text(text)
    return {"status": "passed", "model": MODERATION_MODEL, "modality": "text"}
