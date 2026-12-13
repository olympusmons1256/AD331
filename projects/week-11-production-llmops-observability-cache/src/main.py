from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from openai import APIError, AsyncOpenAI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from redis.exceptions import RedisError

from .agent.backend import PROMPT_VERSION, AgentBackend, DemoEmbedder, OpenAIEmbedder
from .cache.semantic_cache import SemanticCache, cache_scope
from .config import Settings
from .telemetry.tracing import create_tracer_provider, current_trace_id


logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str = Field(min_length=1, max_length=128)
    cacheable: bool = False
    force_refresh: bool = False
    use_tools: bool = False
    temperature: float = Field(default=0, ge=0, le=2)


def create_app(
    settings: Settings | None = None,
    cache: SemanticCache | None = None,
    agent: AgentBackend | None = None,
    tracer_provider: TracerProvider | None = None,
) -> FastAPI:
    config = settings or Settings()
    provider = tracer_provider or create_tracer_provider(config.otel_exporter_otlp_endpoint)
    tracer = provider.get_tracer("llmops.agent")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        redis = None
        client = None
        try:
            if cache is None:
                redis = Redis.from_url(config.redis_url, decode_responses=False)
                if not config.demo_mode:
                    client = AsyncOpenAI(api_key=config.openai_api_key.get_secret_value())
                embedder = DemoEmbedder() if config.demo_mode else OpenAIEmbedder(client, config.embedding_model)
                app.state.cache = SemanticCache(redis, embedder, config.semantic_cache_threshold, config.cache_ttl_seconds)
                await app.state.cache.create_index()
            else:
                app.state.cache = cache
            app.state.agent = agent or AgentBackend(
                client, config.openai_model, tracer,
                config.input_price_per_million, config.output_price_per_million,
            )
            app.state.stats = {"requests": 0, "cache_hits": 0, "tokens_saved": 0, "estimated_generation_cost_saved_usd": 0.0}
            yield
        finally:
            if client is not None:
                await client.close()
            if redis is not None:
                await redis.aclose()
            if tracer_provider is None:
                provider.shutdown()

    app = FastAPI(title="LLMOps Cockpit", lifespan=lifespan)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider, excluded_urls="health")

    @app.get("/")
    async def index():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/health")
    async def health(request: Request):
        try:
            if not await request.app.state.cache.redis.ping():
                raise HTTPException(status_code=503, detail="Redis ping failed")
        except RedisError as exc:
            raise HTTPException(status_code=503, detail="Redis unavailable") from exc
        return {"status": "ok", "redis": "ok"}

    @app.get("/api/metrics")
    async def metrics(request: Request):
        return request.app.state.stats

    @app.post("/api/chat")
    async def chat(body: ChatRequest, request: Request):
        started = time.perf_counter()
        if not body.message.strip():
            raise HTTPException(status_code=422, detail="Message cannot be blank")
        stats = request.app.state.stats
        stats["requests"] += 1
        eligible = body.cacheable and not body.use_tools and body.temperature == 0
        embedding_tokens = 0
        embedding_ms = 0.0
        lookup_ms = 0.0
        hit = None
        vector = None
        scope = cache_scope(
            body.session_id, config.openai_model,
            "demo" if config.demo_mode else config.embedding_model,
            PROMPT_VERSION, body.message,
        )
        try:
            with tracer.start_as_current_span("agent.run") as span:
                span.set_attribute("cache.eligible", eligible)
                span.set_attribute("cache.force_refresh", body.force_refresh)
                if eligible:
                    with tracer.start_as_current_span("cache.embedding") as embedding_span:
                        embedding_started = time.perf_counter()
                        vector, embedding_tokens = await request.app.state.cache.embed(body.message)
                        embedding_ms = (time.perf_counter() - embedding_started) * 1000
                        embedding_span.set_attribute("gen_ai.usage.input_tokens", embedding_tokens)
                    if not body.force_refresh:
                        with tracer.start_as_current_span("cache.lookup") as lookup_span:
                            hit, lookup_ms = await request.app.state.cache.lookup(scope, vector)
                            lookup_span.set_attribute("cache.hit", hit is not None)
                            lookup_span.set_attribute("cache.lookup_ms", lookup_ms)
                            if hit:
                                lookup_span.set_attribute("cache.similarity", hit.similarity)
                span.set_attribute("cache.hit", hit is not None)
                embedding_cost = embedding_tokens * config.embedding_price_per_million / 1_000_000
                if hit:
                    stats["cache_hits"] += 1
                    stats["tokens_saved"] += hit.tokens_saved
                    stats["estimated_generation_cost_saved_usd"] += hit.estimated_generation_cost_saved_usd
                    result = {
                        "response": hit.response, "cached": True, "similarity": hit.similarity,
                        "tokens_saved": hit.tokens_saved,
                        "estimated_generation_cost_saved_usd": hit.estimated_generation_cost_saved_usd,
                        "generation_cost_usd": 0.0, "input_tokens": 0, "output_tokens": 0,
                    }
                else:
                    generated = await request.app.state.agent.generate(body.message, body.use_tools, body.temperature)
                    generation_cost = (
                        generated.input_tokens * config.input_price_per_million
                        + generated.output_tokens * config.output_price_per_million
                    ) / 1_000_000
                    span.set_attribute("gen_ai.usage.input_tokens", generated.input_tokens)
                    span.set_attribute("gen_ai.usage.output_tokens", generated.output_tokens)
                    span.set_attribute("cost.generation_usd", generation_cost)
                    if eligible and vector is not None:
                        with tracer.start_as_current_span("cache.store"):
                            await request.app.state.cache.store(
                                scope, body.message, vector, generated.text,
                                generated.input_tokens + generated.output_tokens, generation_cost,
                            )
                    result = {
                        "response": generated.text, "cached": False, "similarity": None,
                        "tokens_saved": 0, "estimated_generation_cost_saved_usd": 0.0,
                        "generation_cost_usd": generation_cost,
                        "input_tokens": generated.input_tokens, "output_tokens": generated.output_tokens,
                    }
                result.update({
                    "trace_id": current_trace_id(), "embedding_tokens": embedding_tokens,
                    "embedding_cost_usd": embedding_cost, "embedding_ms": round(embedding_ms, 2),
                    "cache_lookup_ms": round(lookup_ms, 2),
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                    "demo_mode": config.demo_mode,
                    "trace_url": f"{config.jaeger_ui_url.rstrip('/')}/trace/{current_trace_id()}",
                    "tracing_export_enabled": bool(config.otel_exporter_otlp_endpoint),
                })
                return result
        except (RedisError, APIError) as exc:
            logger.warning("Chat dependency failed: %s", type(exc).__name__)
            raise HTTPException(status_code=503, detail="Cache or model service unavailable") from exc
        except ValueError as exc:
            logger.warning("Chat processing failed: %s", type(exc).__name__)
            raise HTTPException(status_code=422, detail="Unable to process the supplied request") from exc

    return app


app = create_app()
