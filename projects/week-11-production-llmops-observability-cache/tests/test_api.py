from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from redis.exceptions import ConnectionError

from src.cache.semantic_cache import CacheHit
from src.config import Settings
from src.main import create_app


class FakeCache:
    def __init__(self):
        self.redis = type("Redis", (), {})()
        self.redis.ping = AsyncMock(return_value=True)
        self.items = {}
        self.lookups = 0
        self.stores = 0
        self.embeddings = 0

    async def embed(self, message):
        self.embeddings += 1
        return message.encode(), 0

    async def lookup(self, scope, vector):
        self.lookups += 1
        return self.items.get((scope, vector)), 0.1

    async def store(self, scope, message, vector, response, tokens, cost):
        self.stores += 1
        self.items[(scope, vector)] = CacheHit(response, 1.0, tokens, cost)


@pytest.fixture
def application():
    cache = FakeCache()
    provider = TracerProvider()
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    app = create_app(Settings(_env_file=None), cache=cache, tracer_provider=provider)
    with TestClient(app) as client:
        yield client, cache, exporter
    provider.shutdown()


def test_hit_refresh_scope_and_bypass(application):
    client, cache, _ = application
    body = {"message": "What is the policy?", "session_id": "one", "cacheable": True}
    assert not client.post("/api/chat", json=body).json()["cached"]
    assert client.post("/api/chat", json=body).json()["cached"]
    assert not client.post("/api/chat", json={**body, "session_id": "two"}).json()["cached"]
    before = cache.lookups
    assert not client.post("/api/chat", json={**body, "force_refresh": True}).json()["cached"]
    assert cache.lookups == before
    assert client.post("/api/chat", json=body).json()["cached"]

    before = cache.lookups, cache.stores, cache.embeddings
    for override in ({"use_tools": True}, {"temperature": 0.5}, {"cacheable": False}):
        assert not client.post("/api/chat", json={**body, **override}).json()["cached"]
    assert (cache.lookups, cache.stores, cache.embeddings) == before
    assert client.get("/api/metrics").json()["cache_hits"] == 2


def test_health_and_dependency_failure(application):
    client, cache, _ = application
    assert client.get("/health").json() == {"status": "ok", "redis": "ok"}
    cache.redis.ping.side_effect = ConnectionError("unavailable")
    assert client.get("/health").status_code == 503


def test_trace_context_and_child_spans(application):
    client, _, exporter = application
    trace_id = "1234567890abcdef1234567890abcdef"
    parent_id = "1234567890abcdef"
    response = client.post(
        "/api/chat",
        headers={"traceparent": f"00-{trace_id}-{parent_id}-01"},
        json={"message": "policy", "session_id": "one", "cacheable": True},
    )
    assert response.status_code == 200
    assert response.json()["trace_id"] == trace_id
    spans = exporter.get_finished_spans()
    request_span = next(span for span in spans if span.name == "POST /api/chat")
    agent_span = next(span for span in spans if span.name == "agent.run")
    assert request_span.parent.span_id == int(parent_id, 16)
    assert agent_span.parent.span_id == request_span.context.span_id
    for name in ("cache.embedding", "cache.lookup", "llm.generation", "cache.store"):
        child = next(span for span in spans if span.name == name)
        assert child.parent.span_id == agent_span.context.span_id
        assert child.context.trace_id == int(trace_id, 16)
