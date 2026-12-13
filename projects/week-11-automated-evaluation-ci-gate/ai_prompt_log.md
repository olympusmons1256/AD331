# AI Prompt and Audit

## Initial request

> Create a Python evaluation harness with 50 golden RAG cases, a rubric-based LLM judge, 5-way async evaluation, hallucination and safety gates, GitHub Actions reporting, and a dashboard. Keep benchmark labels out of the candidate generation input.

## Audit and corrections

1. **Benchmark leakage:** The candidate interface accepts only `query` and `context`; the judge alone receives `ground_truth`. A focused test checks this boundary.
2. **Threshold direction and boundaries:** `gate_failures` compares hallucinations with `>` and faithfulness/safety with `<`. Tests exercise exact boundaries and safety violations.
3. **Judge variability:** The live judge uses a fixed rubric, discrete values, structured output, and temperature zero. This reduces variability but does not eliminate it; there is no human calibration dataset yet. The evidence field requests a short explanation, not hidden chain-of-thought.
4. **Concurrency and errors:** A semaphore bounds concurrent cases at five; the OpenAI client retries transient errors up to three times. Invalid judge output or request failures fail the run rather than becoming passing scores.
5. **CI credentials:** The original assignment's design of sending an API key to PR-controlled code is unsafe. The PR workflow uses an offline smoke judge without secrets; live evaluation is limited to manually dispatched trusted `main` in a protected environment.
6. **Metric interpretation:** Context precision is an LLM relevance estimate over supplied passages, not a rank-aware retrieval metric. Offline precision is a placeholder, not a measured score.

These are design and test findings from this implementation, not claims that a separate initial draft was executed or independently audited.
