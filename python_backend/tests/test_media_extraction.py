import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.file_extraction import FileExtraction
from app.services import media_extraction


class FakeDB:
    def __init__(self, existing=None):
        self.existing = existing
        self.added = []

    def get(self, model, record_id):
        assert model is FileExtraction
        if self.existing is not None and self.existing.id == record_id:
            return self.existing
        return None

    def add(self, record):
        self.added.append(record)


@pytest.fixture
def file_record():
    return SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        original_filename="sample.png",
        extension=".png",
    )


def test_image_extraction_returns_searchable_description(
    monkeypatch, tmp_path
):
    image_path = tmp_path / "sample.png"
    image_path.write_bytes(b"fake-image-bytes")

    calls = []

    fake_client = SimpleNamespace(
        responses=SimpleNamespace(
            create=lambda **kwargs: (
                calls.append(kwargs)
                or SimpleNamespace(
                    output_text="A chart showing revenue of 100."
                )
            )
        )
    )

    monkeypatch.setattr(
        media_extraction, "_client", lambda: fake_client
    )
    monkeypatch.setattr(
        media_extraction.settings, "openai_vision_model", "test-vision"
    )

    text, extraction_type, model = (
        media_extraction.extract_media_content(image_path, ".png")
    )

    assert text == "A chart showing revenue of 100."
    assert extraction_type == "image_description"
    assert model == "test-vision"
    assert calls[0]["model"] == "test-vision"
    image_input = calls[0]["input"][0]["content"][1]
    assert image_input["type"] == "input_image"
    assert image_input["image_url"].startswith("data:image/png;base64,")


def test_audio_extraction_returns_transcript(monkeypatch, tmp_path):
    audio_path = tmp_path / "sample.wav"
    audio_path.write_bytes(b"fake-audio-bytes")

    calls = []

    def transcribe(**kwargs):
        calls.append(kwargs)
        assert kwargs["file"].read() == b"fake-audio-bytes"
        return SimpleNamespace(text="Revenue increased last quarter.")

    fake_client = SimpleNamespace(
        audio=SimpleNamespace(
            transcriptions=SimpleNamespace(create=transcribe)
        )
    )

    monkeypatch.setattr(
        media_extraction, "_client", lambda: fake_client
    )
    monkeypatch.setattr(
        media_extraction.settings,
        "openai_transcription_model",
        "test-transcription",
    )

    text, extraction_type, model = (
        media_extraction.extract_media_content(audio_path, ".wav")
    )

    assert text == "Revenue increased last quarter."
    assert extraction_type == "audio_transcription"
    assert model == "test-transcription"
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("extension", "response_text", "error"),
    [
        (".png", "   ", "No searchable content"),
        (".wav", "", "No speech transcript"),
    ],
)
def test_empty_media_output_is_rejected(
    monkeypatch, tmp_path, extension, response_text, error
):
    path = tmp_path / f"sample{extension}"
    path.write_bytes(b"fake-media-bytes")

    fake_client = SimpleNamespace(
        responses=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                output_text=response_text
            )
        ),
        audio=SimpleNamespace(
            transcriptions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(text=response_text)
            )
        ),
    )
    monkeypatch.setattr(
        media_extraction, "_client", lambda: fake_client
    )

    with pytest.raises(ValueError, match=error):
        media_extraction.extract_media_content(path, extension)


def test_save_extraction_creates_record(file_record):
    db = FakeDB()

    media_extraction.save_extraction(
        db,
        file_record,
        extraction_type="image_description",
        model_name="test-vision",
        status="completed",
        extracted_text="Extracted chart content",
    )

    assert len(db.added) == 1
    record = db.added[0]
    assert record.id == file_record.id
    assert record.file_id == file_record.id
    assert record.user_id == file_record.user_id
    assert record.status == "completed"
    assert record.extracted_text == "Extracted chart content"


def test_save_extraction_preserves_previous_text_during_retry(
    file_record,
):
    existing = SimpleNamespace(
        id=file_record.id,
        extracted_text="Previous successful extraction",
        error_message=None,
        extraction_metadata=None,
        extraction_type="image_description",
        provider="openai",
        model_name="old-model",
        status="completed",
    )
    db = FakeDB(existing=existing)

    media_extraction.save_extraction(
        db,
        file_record,
        extraction_type="image_description",
        model_name="new-model",
        status="processing",
    )

    assert existing.status == "processing"
    assert existing.model_name == "new-model"
    assert existing.extracted_text == "Previous successful extraction"
    assert db.added == []


def test_save_extraction_updates_text_after_success(file_record):
    existing = SimpleNamespace(
        id=file_record.id,
        extracted_text="Old text",
        error_message="Previous failure",
        extraction_metadata=None,
        extraction_type="image_description",
        provider="openai",
        model_name="old-model",
        status="failed",
    )
    db = FakeDB(existing=existing)

    media_extraction.save_extraction(
        db,
        file_record,
        extraction_type="image_description",
        model_name="new-model",
        status="completed",
        extracted_text="New extracted text",
        error_message=None,
    )

    assert existing.status == "completed"
    assert existing.extracted_text == "New extracted text"
    assert existing.error_message is None

def test_huggingface_image_extraction_uses_configured_hosted_model(
    monkeypatch, tmp_path
):
    image_path = tmp_path / "sample.png"
    image_path.write_bytes(b"fake-image-bytes")
    calls = []

    fake_client = SimpleNamespace(
        image_to_text=lambda path, model: (
            calls.append((path, model))
            or [{"generated_text": "A bar chart with three columns."}]
        )
    )
    monkeypatch.setattr(media_extraction.settings, "media_provider", "huggingface")
    monkeypatch.setattr(media_extraction.settings, "huggingface_vision_model", "test/blip")
    monkeypatch.setattr(media_extraction, "_huggingface_client", lambda: fake_client)

    text, extraction_type, model = media_extraction.extract_media_content(
        image_path, ".png"
    )

    assert text == "A bar chart with three columns."
    assert extraction_type == "image_description"
    assert model == "test/blip"
    assert calls == [(image_path, "test/blip")]


def test_huggingface_audio_extraction_uses_configured_hosted_model(
    monkeypatch, tmp_path
):
    audio_path = tmp_path / "sample.wav"
    audio_path.write_bytes(b"fake-audio-bytes")
    calls = []

    fake_client = SimpleNamespace(
        automatic_speech_recognition=lambda path, model: (
            calls.append((path, model))
            or {"text": "The service is unavailable."}
        )
    )
    monkeypatch.setattr(media_extraction.settings, "media_provider", "huggingface")
    monkeypatch.setattr(media_extraction.settings, "huggingface_audio_model", "test/whisper")
    monkeypatch.setattr(media_extraction, "_huggingface_client", lambda: fake_client)

    text, extraction_type, model = media_extraction.extract_media_content(
        audio_path, ".wav"
    )

    assert text == "The service is unavailable."
    assert extraction_type == "audio_transcription"
    assert model == "test/whisper"
    assert calls == [(audio_path, "test/whisper")]
