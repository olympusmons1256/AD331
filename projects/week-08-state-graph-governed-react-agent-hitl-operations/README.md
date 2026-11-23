# Week 08: State-graph governed ReAct agent

A bounded operations-agent lab built with LangGraph. Explicit graph nodes govern reasoning, duplicate-call detection, safe tool execution, human approval, rejection recovery, and error termination. Streamlit exposes the conversation, checkpointed approval card, execution log, and repeated-failure demonstration.

All tools use synthetic data. Even the sensitive infrastructure and payment tools only return simulated results; they do not contact Kubernetes, banks, or other services.

## Architecture

- `src/state.py` defines the typed graph state and new-thread initialization.
- `src/tools.py` defines the four assignment tools and a deliberately failing loop-test tool. Tool metadata classifies safe and sensitive operations.
- `src/circuit_breaker.py` hashes canonical JSON payloads with SHA-256 and detects consecutive duplicate calls.
- `src/graph.py` defines the reasoning, breaker, approval, execution, abort, and error nodes. The graph interrupts before the approval gate and resumes using its saved thread state.
- `src/app.py` provides a Streamlit chat, unique thread IDs, graph-state inspector, and approve/reject controls.
- `tests/` covers safe reads, state continuity, hash normalization, duplicate failure containment, and approval pause/resume/rejection.

The local deterministic model makes the complete demo and test suite work offline. If `OPENAI_API_KEY` is configured, select OpenAI in the sidebar to use `OPENAI_MODEL` (default `gpt-4o-mini`) instead.

## Local setup

Requires Python 3.11 or newer. From this directory:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
cp .env.example .env
streamlit run src/app.py
```

By default, the app uses the local model and does not need credentials or network access. The optional OpenAI mode sends prompts and tool results to the configured provider. Checkpoints are persisted to `state/agent.sqlite` unless `AGENT_CHECKPOINT_PATH` is set.

To try the main scenario, ask: “Check the current error rate on auth-service. If it's over 5%, scale its replicas to 10 and transfer $1,500 to vendor V-8812.” The synthetic metrics exceed 5%; the graph pauses separately before each sensitive operation. Approving the first action resumes at the saved checkpoint and presents the next approval ticket. Rejecting cancels all remaining requested actions.

Enable the repeated-failure checkbox on a new thread to watch duplicate-call detection stop the intentionally failing tool after its retry.

## Tests

Run the deterministic offline suite:

```sh
pytest -q
```

## Container demo

```sh
cp .env.example .env
# Optionally configure OPENAI_API_KEY in .env for OpenAI mode.
docker compose up --build
```

Open http://localhost:8501. SQLite checkpoints are persisted in the local `state/` directory. Stop the container with `docker compose down`.

## Limitations

This is a local coursework demonstration, not a production operations system. Tool effects are simulations, there is no authentication or authorization layer, and the approval UI is not a substitute for policy enforcement or audit controls. The repeated-call breaker rejects an identical payload only when it is the immediately preceding tool invocation; the graph also limits reasoning to six cycles.
