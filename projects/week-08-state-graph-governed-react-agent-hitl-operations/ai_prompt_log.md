# AI prompt and implementation review log

## Initial implementation brief

Build a Python 3.11+ LangGraph ReAct agent with typed state, checkpointed conversational threads, bounded reasoning, SHA-256 duplicate-call detection, safe versus sensitive tools, and an approval interruption before sensitive execution. Include a Streamlit operator console, offline test coverage, and a Docker deployment example.

## Design and verification notes

- The graph returns state updates rather than mutating the checkpointed state in place. Conversation messages use LangGraph's `add_messages` reducer.
- Sensitive calls are stored as approval tickets before the graph pauses. The operator updates only the checkpoint's approval decision and resumes the same thread; rejection routes to `abort_recovery` and marks all outstanding tool calls cancelled.
- Tool fingerprints use sorted-key canonical JSON and SHA-256. Only an immediately consecutive duplicate is rejected, so a tool can be used again after another distinct call.
- The reasoning node is bounded to six cycles. Tool failures become explicit error `ToolMessage` values rather than success-shaped results; a repeated identical failure is then stopped by the breaker.
- The Streamlit UI generates unique thread IDs and uses a SQLite checkpointer. The local model and synthetic tool results make the demo/tests deterministic; OpenAI is optional.
- Sensitive tools are simulated and do not perform financial or infrastructure operations.

## Review checklist

- **State mutation:** Nodes return updates; no state list is appended to in place.
- **Rejection cycle:** Rejection cancels outstanding calls and terminates through `abort_recovery`; it does not ask the model to retry the rejected action.
- **Hash normalization:** Canonical JSON sorts keys and uses compact separators before hashing.
- **Thread isolation:** The UI creates a UUID per conversation and passes it as LangGraph's `thread_id`.
- **Checkpoint resume:** Tests assert the graph pauses at `human_approval_gate`, resumes the approved action, then pauses before the next sensitive action.

## Findings from the QA pass

- The first graph pass derived pending tool calls from the most recent message. After execution appended a `ToolMessage`, the remaining calls in the assistant's batch were no longer visible to the breaker. The final state keeps the active batch and call index explicitly until that batch is complete.
- The first local model pass considered the most recent tool result anywhere in the thread, which could let a previous turn influence a new request. It now uses a tool result only when that result is the latest message.
- The local model evaluates an explicitly stated error-rate threshold against the synthetic metric before requesting any sensitive operation. A missing or malformed metric prevents the requested mutation.
- The SQLite-backed Streamlit checkpointer was closed and reopened in a smoke test; the thread state and reasoning-cycle count were restored.

## Automated QA

Run `pytest -q` from this project directory. The suite uses LangGraph's in-memory checkpointer and does not require OpenAI credentials or external services.
