from __future__ import annotations

import hashlib
import math
import re
import struct
import time
from dataclasses import dataclass
from typing import Protocol

from redis.asyncio import Redis
from redis.exceptions import ResponseError
from redis.commands.search.field import TagField, VectorField
from redis.commands.search.index_definition import IndexDefinition, IndexType
from redis.commands.search.query import Query


DIMENSIONS = 1536
INDEX = "llmops-cache-v1"
PREFIX = "llmops:entry:"


class Embedder(Protocol):
    async def embed(self, text: str) -> tuple[list[float], int]: ...


@dataclass(frozen=True)
class CacheHit:
    response: str
    similarity: float
    tokens_saved: int
    estimated_generation_cost_saved_usd: float


def vector_bytes(vector: list[float]) -> bytes:
    if len(vector) != DIMENSIONS or not all(math.isfinite(value) for value in vector):
        raise ValueError(f"Embedding must contain {DIMENSIONS} finite values")
    if not any(vector):
        raise ValueError("Embedding cannot be the zero vector")
    return struct.pack(f"<{DIMENSIONS}f", *vector)


def cache_scope(session_id: str, model: str, embedding_model: str, prompt_version: str, message: str) -> str:
    # Keep obvious polarity and numeric changes out of each other's candidate sets.
    guards = sorted(re.findall(r"\b(?:not|no|never|without|except|unless|\d+(?:\.\d+)?)\b", message.lower()))
    value = "\0".join([session_id, model, embedding_model, prompt_version, ",".join(guards)])
    return hashlib.sha256(value.encode()).hexdigest()


class SemanticCache:
    def __init__(self, redis: Redis, embedder: Embedder, threshold: float, ttl: int):
        self.redis = redis
        self.embedder = embedder
        self.threshold = threshold
        self.ttl = ttl

    async def create_index(self) -> None:
        try:
            await self.redis.ft(INDEX).info()
            return
        except ResponseError as exc:
            if "unknown index" not in str(exc).lower():
                raise
        try:
            await self.redis.ft(INDEX).create_index(
                [
                    TagField("scope"),
                    VectorField("embedding", "HNSW", {
                        "TYPE": "FLOAT32", "DIM": DIMENSIONS, "DISTANCE_METRIC": "COSINE",
                        "M": 16, "EF_CONSTRUCTION": 200,
                    }),
                ],
                definition=IndexDefinition(prefix=[PREFIX], index_type=IndexType.HASH),
            )
        except ResponseError as exc:
            if "index already exists" not in str(exc).lower():
                raise

    async def embed(self, message: str) -> tuple[bytes, int]:
        values, tokens = await self.embedder.embed(message)
        return vector_bytes(values), tokens

    async def lookup(self, scope: str, vector: bytes) -> tuple[CacheHit | None, float]:
        started = time.perf_counter()
        query = (
            Query(f"(@scope:{{{scope}}})=>[KNN 1 @embedding $vector AS distance]")
            .sort_by("distance")
            .return_fields("distance", "response", "tokens_used", "generation_cost_usd")
            .paging(0, 1)
            .dialect(2)
        )
        result = await self.redis.ft(INDEX).search(query, query_params={"vector": vector})
        elapsed_ms = (time.perf_counter() - started) * 1000
        if not result.docs:
            return None, elapsed_ms
        doc = result.docs[0]
        similarity = 1.0 - float(doc.distance)
        if not math.isfinite(similarity):
            raise ValueError("Redis returned a non-finite vector distance")
        if similarity < self.threshold:
            return None, elapsed_ms
        response = doc.response.decode() if isinstance(doc.response, bytes) else str(doc.response)
        return CacheHit(
            response=response,
            similarity=similarity,
            tokens_saved=int(doc.tokens_used),
            estimated_generation_cost_saved_usd=float(doc.generation_cost_usd),
        ), elapsed_ms

    async def store(
        self, scope: str, message: str, vector: bytes, response: str,
        tokens_used: int, generation_cost_usd: float,
    ) -> None:
        digest = hashlib.sha256((scope + "\0" + message).encode()).hexdigest()
        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.hset(PREFIX + digest, mapping={
                "scope": scope, "embedding": vector, "response": response, "tokens_used": tokens_used,
                "generation_cost_usd": generation_cost_usd,
            })
            pipe.expire(PREFIX + digest, self.ttl)
            await pipe.execute()
