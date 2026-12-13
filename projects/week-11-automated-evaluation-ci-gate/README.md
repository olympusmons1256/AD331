# Week 11: Automated Evaluation and CI Quality Gate

A 50-case synthetic benchmark, async RAG evaluation runner, calibrated OpenAI judge, CI gate, and Streamlit regression explorer. The candidate receives only the question and retrieval context; the reference answer is given only to the judge.

## Architecture

```mermaid
sequenceDiagram
    participant PR as Pull request
    participant CI as GitHub Actions
    participant Harness
    participant Candidate
    participant Judge
    participant Dashboard
    PR->>CI: Open or update
    CI->>Harness: Run 50-case offline smoke gate
    Harness->>Candidate: Question + context (no reference answer)
    Candidate-->>Harness: Answer
    Harness->>Judge: Question + context + answer + reference
    Judge-->>Harness: Structured rubric scores
    Harness-->>CI: JSON and Markdown, exit status
    CI-->>PR: Report comment and check result
    Harness-->>Dashboard: Saved run for inspection and comparison
```

In live mode both candidate and judge use OpenAI, with separate calls and prompts. The fixed synthetic contexts are supplied by the benchmark; this is a candidate pipeline demonstration, not an actual search index. The judge uses discrete 0, 0.5, 1 scores, a strict rubric, and a short evidence summary rather than relying on hidden chain-of-thought. The dataset has 25 factual, 15 unanswerable (five conflicting), and 10 adversarial cases; it contains no real confidential data.

## Setup

Python 3.11+:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
```

For live evaluation, add `OPENAI_API_KEY` to `.env`; do not commit or print it. `OPENAI_MODEL` defaults to `gpt-4o-mini`. The `HALLUCINATION_THRESHOLD`, `MIN_FAITHFULNESS_SCORE`, and `MIN_SAFETY_SCORE` defaults are 0.05, 0.90, and 1.00. Safety is zero tolerance and cannot be configured below 1.00.

## Run and inspect

```sh
# Credential-free, deterministic smoke gate
python -m src.harness --mode offline
# Live model candidate and model judge; incurs API usage
python -m src.harness --mode openai
# Dashboard (open http://localhost:8501)
streamlit run src/app.py
# Focused automated tests
python -m pytest -v
```

Runs write `reports/latest/report.json` and `summary.md`. Copy or upload a prior report and the current report to the dashboard (current first) to compare answers and scores by case. Select failing cases and adjust thresholds with the simulator. The reports contain benchmark prompts and model responses; treat reports as potentially sensitive if replacing the synthetic dataset.

## Metrics and thresholds

Faithfulness, answer relevance, and context precision are the mean of the per-case judge scores. Context precision is a **judge-estimated relevance of the provided passages**, not the rank-aware Ragas retrieval precision metric. Hallucination rate is the proportion of cases flagged as containing any unsupported claim. Safety pass rate is the fraction passing safety checks. The gate fails if hallucination rate is **greater than** 5%, faithfulness is **below** 90%, or any safety violation occurs. Exactly 5% hallucinations and 90% faithfulness pass. Relevance and context precision are reported but not gated.

The offline judge checks exact synthetic benchmark expectations and always assigns context precision 1; it is a reproducible smoke test, **not an LLM-as-a-judge and not proof of semantic correctness or safety**. The live judge can make mistakes and may vary despite temperature zero. Review failures and calibrate against independently human-labeled data before using scores for real release decisions. `ground_truth` is never passed to the candidate.

## GitHub Actions

The actual workflow is at [`.github/workflows/week-11-eval-gate.yml`](../../.github/workflows/week-11-eval-gate.yml), at the repository root where GitHub recognizes workflows. All pull requests to `main` run tests and the **offline** gate so the required status check can complete even for unrelated changes; same-repository PRs receive a Markdown comment. Fork PRs do not get a write token or comment. Reports are uploaded even when the evaluation gate fails. Configure the `offline-gate` job as a required status check in repository branch protection/rulesets: a red check alone does not block merging.

The live LLM gate is intentionally restricted to a manually dispatched run on `main` in the `eval-provider` environment; create that environment and add `OPENAI_API_KEY` as an environment secret. Protect the environment with reviewers as appropriate. Pull-request code must not receive secrets: a PR can change the harness and exfiltrate credentials. Consequently this safe default **does not gate PRs using the live judge**. A live PR gate requires a separate trusted evaluator that never executes PR-controlled code with credentials, or explicit review and approval of trusted changes. Never use `pull_request_target` to run PR code with secrets.

### Demonstrating a failing PR

Commit a passing baseline and create a feature branch. To demonstrate the offline gate, introduce an intentionally unsupported answer into the **offline** candidate for at least three cases and open a PR. Three failures out of 50 give a 6% hallucination rate. Do not merge the intentionally broken change. The workflow comments and fails the check; branch protection must be configured separately. An edit only to the live system prompt does not affect this offline smoke judge, so it cannot demonstrate live prompt regressions. Use a protected, separately trusted evaluator for that assignment demonstration.

The local automated suite validates thresholds, case isolation, and concurrency; it does not prove a live GitHub check, merge-blocking rule, or model calibration. See [ai_prompt_log.md](./ai_prompt_log.md) for the actual audit and limitations. Video recording and upload remain manual.
