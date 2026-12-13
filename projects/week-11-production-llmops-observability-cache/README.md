# Week 11: LLMOps Observability and Semantic Cache

An isolated FastAPI agent demo with Redis HNSW vector search, OpenTelemetry tracing, a Jaeger trace UI, and a web operations cockpit. It defaults to a deterministic local demo; live mode uses OpenAI embeddings and chat. This is a coursework prototype, **not an authenticated production service**.

## Architecture

```mermaid
flowchart LR
    U[Browser / client] --> API[FastAPI agent]
    API --> E[Embedding]
    E --> R[Redis HNSW cosine search]
    R -->|hit| A[Cached response]
    R -->|miss| L[LLM or local demo]
    L --> T[Optional simulated tool]
    L --> R
    API -->|OTLP HTTP| J[Jaeger trace collector and UI]
    A --> U
    L --> U
```

FastAPI request spans propagate W3C `traceparent`; `agent.run` nests cache embedding/search/store, simulated tool, and model generation spans. Model spans record token counts and estimated USD cost. No prompt, response, session ID, or tool payload is added to spans by this application. Jaeger's local UI displays a trace waterfall and the cockpit links to the current trace when export is enabled.

## Cache behavior

- Redis Stack stores 1,536-dimensional `FLOAT32` vectors using an HNSW cosine index (`M=16`, `EF_CONSTRUCTION=200`). Similarity is `1 - cosine_distance`; default hits require similarity **≥ 0.95**.
- Cache use is **opt-in** (`cacheable=true`). Tool requests and nonzero temperature bypass reads and writes. `force_refresh` bypasses reads and refreshes the entry when otherwise eligible.
- Candidate sets are scoped by session ID, chat model, embedding mode/model, prompt version, and a conservative number/negation guard. Entries expire after 24 hours by default.
- These guards cannot establish semantic equivalence or provide authorization. The caller must only opt in for non-sensitive static queries; never use caller-supplied session IDs as a security boundary. There is no authentication or authorization.
- Live mode uses `text-embedding-3-small`; default demo mode uses deterministic hashed word vectors and simulated answers, **not a semantic model**. Demo token and dollar savings are zero.
- `cache_lookup_ms` measures only Redis search. `embedding_ms` and `elapsed_ms` expose the remaining work. No end-to-end sub-20-ms guarantee is made: live embedding requires a network request. Token and generation-cost savings are estimates; embedding calls also cost money.

## Configuration

Copy `.env.example` to `.env`. Never commit credentials. Compose automatically reads the project `.env`; it uses service DNS for Redis and Jaeger.

| Variable | Default | Description |
| --- | --- | --- |
| `DEMO_MODE` | `true` | Deterministic local embedding and simulated agent |
| `OPENAI_API_KEY` | empty | Required when `DEMO_MODE=false` |
| `OPENAI_MODEL` | `gpt-4o-mini` | Chat model |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | 1,536-dimensional embedding model; must support `dimensions` |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis Stack connection outside Compose |
| `SEMANTIC_CACHE_THRESHOLD` | `0.95` | Minimum cosine similarity |
| `CACHE_TTL_SECONDS` | `86400` | Entry lifetime |
| `INPUT_PRICE_PER_MILLION`, `OUTPUT_PRICE_PER_MILLION` | `0.15`, `0.60` | Configurable chat token prices in USD; verify for your model |
| `EMBEDDING_PRICE_PER_MILLION` | `0.02` | Configurable embedding token price |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | empty | OTLP HTTP base URL; Compose sets `http://jaeger:4318` |
| `JAEGER_UI_URL` | `http://localhost:16686` | Browser-visible Jaeger base URL |
| `API_PORT`, `JAEGER_PORT` | `8000`, `16686` | Optional host port overrides for Compose |

## Run locally with containers

Requires Docker and Docker Compose:

```sh
cp .env.example .env
docker compose -p ad331-w11-llmops up --build -d
docker compose -p ad331-w11-llmops ps
curl -f http://localhost:8000/health
```

Open http://localhost:8000 and http://localhost:16686. Submit a static query twice with cache opt-in enabled, then try **force refresh** and the simulated tool. `docker compose -p ad331-w11-llmops down` stops the services without deleting the Redis volume.

The multi-stage Dockerfile builds an isolated Python environment and runs as an unprivileged user. Redis and Jaeger are on an internal network; their storage and OTLP ports are not published. API and Jaeger UI ports bind to localhost. The application additionally joins an outbound network for live API access, and Jaeger joins a separate frontend network so its UI can be published. Redis persists hashes in a named volume, including cached responses; protect the host and volume.

For local Python tests without containers:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -v
```

The tests use fakes for Redis/model calls and an in-memory trace exporter; they do not prove Redis Stack networking, cloud inference, or production latency.

On December 13, 2026, a local Docker demo verified Redis index creation, a cache miss followed by a hit, force refresh, tool bypass, and export of the expected spans to Jaeger. One demo-mode hit measured 0.81 ms end-to-end and 0.48 ms for lookup. This is a single local sample, not a latency benchmark or a live-model result.

## Deployment and limitations

No cloud deployment or public dashboard is included. Before deploying, provision managed Redis Stack/RediSearch with TLS, authenticated access, an OpenTelemetry collector, service authentication, tenant isolation, rate limits, secure secrets, and a network-restricted trace UI. Set a browser-accessible `JAEGER_UI_URL` only behind authentication. The local Compose configuration binds to localhost and is not a cloud deployment manifest. A `traceparent` from the client is propagated, but tracing itself is not access control. The `/api/metrics` counters are process-local and reset on restart.

See [ai_prompt_log.md](./ai_prompt_log.md) for the prompt and audit. Record and upload the required webcam video separately.
