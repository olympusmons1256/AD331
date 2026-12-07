from io import BytesIO
from types import SimpleNamespace

import httpx
from fastapi.testclient import TestClient
from openai import AuthenticationError, BadRequestError
from PIL import Image

from src.main import app


client = TestClient(app)


def expired_key_error():
    response = httpx.Response(401, request=httpx.Request("POST", "https://api.openai.com"))
    return AuthenticationError("expired key", response=response, body=None)


def image_bytes():
    output = BytesIO()
    Image.new("RGB", (20, 20), "red").save(output, format="PNG")
    return output.getvalue()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_analyze_streams_demo_events_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    output = BytesIO()
    Image.new("RGB", (640, 480), "red").save(output, format="PNG")
    response = client.post(
        "/api/analyze",
        data={"query": "highlight damage"},
        files={"image": ("field.png", output.getvalue(), "image/png")},
    )
    assert response.status_code == 200
    assert "event: text" in response.text
    assert "event: box" in response.text


def test_audio_authentication_error_is_visible_to_browser(monkeypatch):
    async def reject_audio(*args):
        raise expired_key_error()

    monkeypatch.setattr("src.main.transcribe_audio", reject_audio)
    response = client.post(
        "/api/analyze",
        headers={"Origin": "http://localhost:3000"},
        files={
            "image": ("field.png", image_bytes(), "image/png"),
            "audio": ("recording.webm", b"audio", "audio/webm"),
        },
    )
    assert response.status_code == 503
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "OpenAI authentication failed" in response.json()["detail"]


def test_invalid_audio_response_is_visible_to_browser(monkeypatch):
    async def reject_audio(*args):
        response = httpx.Response(400, request=httpx.Request("POST", "https://api.openai.com"))
        raise BadRequestError("Invalid file format", response=response, body=None)

    monkeypatch.setattr("src.main.transcribe_audio", reject_audio)
    response = client.post(
        "/api/analyze",
        headers={"Origin": "http://localhost:3000"},
        files={
            "image": ("field.png", image_bytes(), "image/png"),
            "audio": ("recording.webm", b"audio", "audio/webm"),
        },
    )
    assert response.status_code == 422
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "could not transcribe" in response.json()["detail"]


def test_vision_authentication_error_is_streamed(monkeypatch):
    async def reject_vision(**kwargs):
        raise expired_key_error()

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=reject_vision))
    )
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr("src.multimodal_engine.AsyncOpenAI", lambda **kwargs: fake_client)
    response = client.post(
        "/api/analyze",
        files={"image": ("field.png", image_bytes(), "image/png")},
    )
    assert response.status_code == 200
    assert "event: error" in response.text
    assert "OpenAI authentication failed" in response.text
    assert "event: done" not in response.text
