from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import AuthenticationError, BadRequestError

from .media_processor import prepare_image, validate_audio
from .multimodal_engine import stream_grounding, transcribe_audio

load_dotenv()

app = FastAPI(title="Multimodal Grounding API", version="0.1.0")
origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze(
    image: UploadFile = File(...),
    audio: UploadFile | None = File(None),
    query: str = Form(""),
):
    image_content = await image.read()
    prepared = prepare_image(image_content, image.content_type or "")

    transcript = ""
    if audio is not None:
        audio_content = await audio.read()
        try:
            audio_content, audio_type = validate_audio(audio_content, audio.content_type or "")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        try:
            transcript = await transcribe_audio(audio_content, audio_type)
        except AuthenticationError as exc:
            raise HTTPException(
                status_code=503,
                detail="OpenAI authentication failed. Check or replace the backend API key.",
            ) from exc
        except BadRequestError as exc:
            raise HTTPException(
                status_code=422,
                detail="OpenAI could not transcribe the audio. Check the recording and try again.",
            ) from exc

    return StreamingResponse(
        stream_grounding(prepared, query, transcript),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
