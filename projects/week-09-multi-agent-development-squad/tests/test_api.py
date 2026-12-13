import json

from fastapi.testclient import TestClient

from src.app import app
from src.sandbox import SandboxResult


class PassingSandbox:
    def __init__(self, image):
        pass

    def run(self, spec, code):
        return SandboxResult(0, 4, 0, 0, "4 passed")


def test_stream_contains_timeline_and_final_result(monkeypatch):
    monkeypatch.setenv("SQUAD_MODE", "demo")
    monkeypatch.setattr("src.app.DockerSandbox", PassingSandbox)
    with TestClient(app) as client:
        response = client.post("/api/run", json={"request": "token bucket"})
        assert response.status_code == 200
        blocks = response.text.strip().split("\n\n")
        events = [(block.splitlines()[0][7:], json.loads(block.splitlines()[1][6:])) for block in blocks]
        assert [event for event, _ in events] == ["stage", "spec", "stage", "stage", "review", "complete"]
        assert events[-1][1]["status"] == "PASSED"
        assert events[-1][1]["iterations"] == 1


def test_configuration_errors_are_exposed(monkeypatch):
    monkeypatch.setenv("SQUAD_MODE", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with TestClient(app) as client:
        assert client.post("/api/run", json={"request": "token bucket"}).status_code == 503
