# AI Prompt and Audit

## Initial request summary

The assignment requested a Python FastAPI agent with Redis vector semantic caching, OpenTelemetry trace spans, a live cockpit, and Docker Compose. It also specified cache bypass for dynamic requests and tests for thresholds, tracing, and health.

## Audit and corrections

1. **Distance inversion:** Redis returns cosine distance, not similarity. The cache explicitly computes `1 - distance` and tests the threshold at and below 0.95.
2. **Trace propagation:** FastAPI instrumentation accepts incoming W3C context; nested context managers keep cache, tool, and model spans under the request. An in-memory exporter checks parentage.
3. **Dynamic cache pollution:** Cache access requires explicit static-query opt-in; tool calls and nonzero temperatures bypass both read and write. Session/model/prompt namespaces and numeric/negation guards reduce collisions but cannot guarantee semantic equivalence.
4. **Container exposure and secrets:** The image uses an unprivileged runtime user, excludes `.env` from the build context, and leaves Redis/OTLP ports unpublished. Local API and Jaeger bind to localhost. This does not substitute for authentication, TLS, or hosted secret management.
5. **Latency accounting:** Redis lookup, embedding, and total time are separate; an external embedding request prevents a guaranteed sub-20-ms response. Tests check functional behavior, not an unmeasured latency target.
6. **Container integration:** The initial Jaeger tag did not exist, the Redis client rejected an unnecessary non-indexable field, and Jaeger's internal-only network prevented its published UI from being reachable. Corrected the tag, removed the field from the index schema, and attached Jaeger to a separate frontend network. Verified the resulting cache and trace flow locally with Docker.

These are design and test findings, not an independent security audit.
