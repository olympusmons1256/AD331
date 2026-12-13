# Week 09: Multi-Agent Development Squad

A custom async orchestrator coordinates a Product Spec Agent, Coder Agent, and deterministic Reviewer/QA Agent. Typed artifacts pass between roles; each code attempt runs in a fresh, resource-limited Docker container. The loop stops on a passing review or after four attempts. A FastAPI cockpit streams the collaboration timeline.

This is a coursework prototype, not a production security boundary or an autonomous correctness guarantee.

## Architecture

```mermaid
flowchart LR
    U[Product request] --> S[Spec Agent]
    S -->|SpecArtifact without acceptance code| C[Coder Agent]
    S -->|Independent acceptance tests| Q[Reviewer / QA]
    C -->|CodeArtifact| Q
    Q --> D[Isolated Docker pytest runner]
    D --> Q
    Q -->|QAReport: pass| F[Final code and tests]
    Q -->|QAReport: fail, attempts remain| C
    Q -->|four failed attempts| M[Max cycles exceeded]
    O[Async orchestrator] -. coordinates .-> S
    O -. streams events .-> UI[Web cockpit]
```

The spec agent creates requirements, interfaces, test cases, and separate pytest acceptance tests. The coder sees the spec **without the acceptance test source** and, after a failure, only the most recent structured QA report. The reviewer syntax-checks the code, flags a small set of direct dangerous imports/calls, and runs both coder tests and spec-agent acceptance tests. A passing result requires at least one test, zero failures, zero skips, and a successful pytest exit. No cumulative chat history is forwarded.

`SpecArtifact`, `CodeArtifact`, and `QAReport` are Pydantic models in `src/schemas.py`. Reports include bounded output, counts, feedback, and a status. The actual generated `solution.py` and `test_solution.py` are displayed in the cockpit rather than written into the repository.

## Setup and local execution

Requires Python 3.11+, Docker, and a running Docker daemon. From this directory:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
docker compose build sandbox
cp .env.example .env
python -m uvicorn src.app:app --host 127.0.0.1 --port 8009
```

Alternatively, with [uv](https://docs.astral.sh/uv/), use `uv venv --python 3.11`, then `uv pip install --python .venv/bin/python -e '.[dev]'` in place of the first three commands. Open http://localhost:8009. The UI binds to localhost and has no authentication; do not expose it publicly.

The default `SQUAD_MODE=demo` is deterministic and supports only the token-bucket example. Check **Inject a bug** to deliberately break the first implementation: QA rejects it and the second attempt fixes it. Demo mode is not an LLM and does not answer arbitrary requests. For optional model-backed specification and coding, set `SQUAD_MODE=openai`, `OPENAI_API_KEY`, and optionally `OPENAI_MODEL` in `.env`. Live mode sends the request, spec, and QA feedback to OpenAI; do not submit secrets or sensitive data. It requires network access and incurs API charges. The injection toggle is demo-only. Live model calls have not been verified without credentials.

## Containerized app (optional)

**Warning:** This optional profile mounts the host Docker socket into the web app. Anyone who controls that app or its API can potentially control the Docker host. A read-only filesystem or a read-only socket mount does not make the Docker API safe. Use only on a trusted local machine with no untrusted users, and never deploy this configuration publicly. The generated-code sandbox itself receives no Docker socket.

```sh
docker compose -p ad331-week09 build sandbox app
docker compose -p ad331-week09 --profile socket-demo up -d app
docker compose -p ad331-week09 --profile socket-demo ps
# Open http://localhost:8009
docker compose -p ad331-week09 --profile socket-demo down
```

Compose reads `.env` if present; never bake credentials into an image or commit them. The demo profile was verified locally through a complete failed-first-pass and successful-revision HTTP run.

## Sandbox and security limits

Each attempt starts a uniquely named disposable container with no network or host mounts, a read-only root filesystem, a size-limited temporary work directory, an unprivileged user, dropped capabilities, no-new-privileges, PID/memory/CPU limits, and Docker's default security profile. The host passes source as JSON over stdin, never through a shell. Only generated files and tests are written inside the temporary work directory. Docker is asked not to pull missing images. The 10-second outer timeout force-removes the specific container, and output is capped; Docker startup or cleanup errors are reported rather than treated as passes.

This reduces exposure but cannot promise arbitrary code is safe: containers share the host kernel or Docker VM and are not a defense against every kernel or container-runtime escape. The static audit is a small best-effort denylist, not a security scanner. Generated code and tests share an interpreter and work directory, so hostile code can interfere with test collection or reports. Independent acceptance tests and structured reports reduce accidental self-approval but cannot prevent collusion, prompt injection, or fabricated test evidence by malicious generated code. Do not execute untrusted submissions on a valuable host; stronger isolation, a separately trusted verifier, authentication, rate limiting, and independent security review are required for deployment.

## Tests

```sh
python -m pytest -v
RUN_DOCKER_TESTS=1 python -m pytest -v
```

The first command runs offline unit/API tests and skips Docker-specific tests. The second additionally verifies real container filesystem, network, environment, timeout, failure capture, and injected-bug convergence. Build the sandbox image first. Container tests run no OpenAI calls. They do not prove complete isolation or functional correctness of arbitrary generated programs.

See [ai_prompt_log.md](./ai_prompt_log.md) for the audit. The assignment's webcam video and upload must be completed separately.
