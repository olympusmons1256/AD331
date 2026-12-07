from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from src.media_processor import MAX_IMAGE_SIDE, prepare_image, validate_audio
from src.multimodal_engine import transcribe_audio


def make_image(width: int, height: int) -> bytes:
    output = BytesIO()
    Image.new("RGB", (width, height), "navy").save(output, format="PNG")
    return output.getvalue()


def test_image_preserves_aspect_and_resizes_large_side():
    prepared = prepare_image(make_image(4000, 2000), "image/png")
    assert prepared.width == MAX_IMAGE_SIDE
    assert prepared.height == MAX_IMAGE_SIDE // 2
    assert prepared.data_url.startswith("data:image/jpeg;base64,")


def test_image_rejects_unsupported_format():
    with pytest.raises(ValueError, match="Unsupported image"):
        prepare_image(b"not-an-image", "application/pdf")


def test_audio_accepts_webm():
    content, content_type = validate_audio(b"\x1aE\xdf\xa3", "audio/webm")
    assert content
    assert content_type == "audio/webm"


@pytest.mark.parametrize(
    ("content_type", "filename"),
    [("audio/webm", "recording.webm"), ("audio/mp4", "recording.mp4")],
)
async def test_transcription_sends_audio_with_matching_extension(monkeypatch, content_type, filename):
    create = AsyncMock(return_value=SimpleNamespace(text="inspection"))
    fake_client = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr("src.multimodal_engine.AsyncOpenAI", lambda **kwargs: fake_client)
    assert await transcribe_audio(b"audio", content_type) == "inspection"
    assert create.await_args.kwargs["file"] == (filename, b"audio", content_type)
