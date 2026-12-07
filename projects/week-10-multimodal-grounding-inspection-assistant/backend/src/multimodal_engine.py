from __future__ import annotations

import html
import json
import os
import re
from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI, AuthenticationError

from .media_processor import AUDIO_EXTENSIONS, PreparedImage
from .schemas import GroundedBox


BOX_TAG = re.compile(
    r"<box\s+([^>]*?)\s*/>",
    re.IGNORECASE,
)
ATTRIBUTE = re.compile(r"([A-Za-z_]+)\s*=\s*(['\"])(.*?)\2")


class BoxParser:
    def __init__(self) -> None:
        self.buffer = ""

    def feed(self, text: str) -> tuple[str, list[GroundedBox]]:
        self.buffer += text
        boxes: list[GroundedBox] = []
        output_parts: list[str] = []
        cursor = 0

        for match in BOX_TAG.finditer(self.buffer):
            output_parts.append(self.buffer[cursor:match.start()])
            raw_attributes = match.group(1)
            attrs = {
                key: html.unescape(value)
                for key, _quote, value in ATTRIBUTE.findall(raw_attributes)
            }
            try:
                box = GroundedBox(
                    label=attrs["label"],
                    ymin=float(attrs["ymin"]),
                    xmin=float(attrs["xmin"]),
                    ymax=float(attrs["ymax"]),
                    xmax=float(attrs["xmax"]),
                    severity=attrs.get("severity", "MED").upper(),
                )
                boxes.append(box)
            except (KeyError, ValueError, TypeError):
                pass
            cursor = match.end()

        suffix = self.buffer[cursor:]
        tag_start = suffix.rfind("<")
        if tag_start >= 0 and ">" not in suffix[tag_start:]:
            output_parts.append(suffix[:tag_start])
            self.buffer = suffix[tag_start:]
        else:
            output_parts.append(suffix)
            self.buffer = ""

        return "".join(output_parts), boxes


def sse_event(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def transcribe_audio(audio: bytes, content_type: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return ""
    client = AsyncOpenAI(api_key=api_key)
    result = await client.audio.transcriptions.create(
        model="whisper-1",
        file=(f"recording.{AUDIO_EXTENSIONS[content_type]}", audio, content_type),
    )
    return result.text


async def stream_grounding(
    image: PreparedImage,
    query: str,
    transcript: str,
) -> AsyncIterator[str]:
    api_key = os.getenv("OPENAI_API_KEY")
    prompt = (
        f"Analyze this image for: {query or 'visible objects and anomalies'}.\n"
        f"Optional voice intent: {transcript or 'none'}.\n"
        "Explain findings briefly in markdown. For each key entity emit exactly "
        "one strict tag of the form "
        "<box label='...' ymin='...' xmin='...' ymax='...' xmax='...' severity='LOW|MED|HIGH' /> "
        "with coordinates normalized from 0 to 1000."
    )

    if not api_key:
        yield sse_event("text", {"text": "Demo mode: add OPENAI_API_KEY to analyze the uploaded image.\n\n"})
        yield sse_event("box", {"label": "Example region", "ymin": 120, "xmin": 100, "ymax": 420, "xmax": 480, "severity": "MED"})
        yield sse_event("done", {})
        return

    client = AsyncOpenAI(api_key=api_key)
    parser = BoxParser()
    try:
        stream = await client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image.data_url, "detail": "high"}},
                ],
            }],
            stream=True,
            temperature=0,
        )

        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if not delta:
                continue
            clean, boxes = parser.feed(delta)
            if clean:
                yield sse_event("text", {"text": clean})
            for box in boxes:
                yield sse_event("box", box.model_dump())
    except AuthenticationError:
        yield sse_event("error", {"message": "OpenAI authentication failed. Check or replace the backend API key."})
        return
    yield sse_event("done", {})
