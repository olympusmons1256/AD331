from __future__ import annotations

import base64
import io
from dataclasses import dataclass

from PIL import Image


MAX_IMAGE_SIDE = 2048
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
AUDIO_EXTENSIONS = {
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/webm": "webm",
    "video/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "mp4",
}


@dataclass(frozen=True)
class PreparedImage:
    data_url: str
    width: int
    height: int


def prepare_image(content: bytes, content_type: str) -> PreparedImage:
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise ValueError("Unsupported image type; use PNG, JPEG, or WebP")

    with Image.open(io.BytesIO(content)) as image:
        image.load()
        if image.width > MAX_IMAGE_SIDE or image.height > MAX_IMAGE_SIDE:
            image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)
        rgb = image.convert("RGB")
        width, height = rgb.size
        output = io.BytesIO()
        rgb.save(output, format="JPEG", quality=88, optimize=True)

    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return PreparedImage(
        data_url=f"data:image/jpeg;base64,{encoded}",
        width=width,
        height=height,
    )


def validate_audio(content: bytes, content_type: str) -> tuple[bytes, str]:
    if not content:
        raise ValueError("Audio file is empty")
    if content_type not in AUDIO_EXTENSIONS:
        raise ValueError("Unsupported audio type")
    return content, content_type
