from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from redis.exceptions import ResponseError

from src.agent.backend import DemoEmbedder
from src.cache.semantic_cache import DIMENSIONS, SemanticCache, cache_scope, vector_bytes


@pytest.mark.asyncio
async def test_missing_index_is_created():
    redis = MagicMock()
    redis.ft.return_value.info = AsyncMock(side_effect=ResponseError("Unknown index name"))
    redis.ft.return_value.create_index = AsyncMock()
    cache = SemanticCache(redis, DemoEmbedder(), 0.95, 86400)

    await cache.create_index()

    redis.ft.return_value.create_index.assert_awaited_once()


@pytest.mark.parametrize("vector", [[1.0], [0.0] * DIMENSIONS, [float("nan")] * DIMENSIONS])
def test_invalid_vectors_are_rejected(vector):
    with pytest.raises(ValueError):
        vector_bytes(vector)


@pytest.mark.parametrize(
    ("distance", "expected_hit"),
    [(0.0, True), (0.05, True), (0.051, False)],
)
@pytest.mark.asyncio
async def test_cosine_distance_threshold(distance, expected_hit):
    redis = MagicMock()
    redis.ft.return_value.search = AsyncMock(return_value=SimpleNamespace(docs=[
        SimpleNamespace(distance=distance, response=b"answer", tokens_used="42", generation_cost_usd="0.001")
    ]))
    cache = SemanticCache(redis, DemoEmbedder(), 0.95, 86400)
    vector = vector_bytes([1.0] + [0.0] * (DIMENSIONS - 1))

    hit, elapsed = await cache.lookup("scope", vector)

    assert (hit is not None) is expected_hit
    assert elapsed >= 0
    if hit:
        assert hit.response == "answer"
        assert hit.tokens_saved == 42
    assert redis.ft.return_value.search.await_args.kwargs["query_params"]["vector"] == vector


def test_scope_isolates_context_and_guards_numbers_and_negation():
    def scope(session="a", model="model", message="allow 10 requests"):
        return cache_scope(session, model, "embedding", "v1", message)

    assert scope() == scope(message="requests allow 10")
    assert scope() != scope(session="b")
    assert scope() != scope(model="other")
    assert scope() != scope(message="allow 20 requests")
    assert scope() != scope(message="do not allow 10 requests")


@pytest.mark.asyncio
async def test_store_sets_expiration_in_same_transaction():
    redis = MagicMock()
    pipe = redis.pipeline.return_value.__aenter__.return_value
    pipe.hset = MagicMock()
    pipe.expire = MagicMock()
    pipe.execute = AsyncMock()
    cache = SemanticCache(redis, DemoEmbedder(), 0.95, 123)

    await cache.store("scope", "question", b"vector", "answer", 12, 0.01)

    redis.pipeline.assert_called_once_with(transaction=True)
    key = pipe.hset.call_args.args[0]
    assert pipe.hset.call_args.kwargs["mapping"]["response"] == "answer"
    pipe.expire.assert_called_once_with(key, 123)
    pipe.execute.assert_awaited_once()
