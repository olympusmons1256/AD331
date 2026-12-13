from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

from .judge import RubricJudge
from .pipeline import CandidatePipeline
from .schemas import EvalCase, EvalReport, EvalResult, Metrics, Thresholds


ROOT = Path(__file__).resolve().parent.parent


def load_benchmark(path: Path) -> list[EvalCase]:
    cases = []
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if line.strip():
                try:
                    cases.append(EvalCase.model_validate_json(line))
                except ValueError as exc:
                    raise ValueError(f"Invalid benchmark case at line {line_number}: {exc}") from exc
    if len(cases) != 50:
        raise ValueError(f"Expected exactly 50 benchmark cases, found {len(cases)}")
    if len({case.id for case in cases}) != len(cases):
        raise ValueError("Benchmark case IDs must be unique")
    return cases


def aggregate(results: list[EvalResult]) -> Metrics:
    if not results:
        raise ValueError("Cannot aggregate an empty evaluation")
    count = len(results)
    return Metrics(
        count=count,
        mean_faithfulness=sum(r.judge.faithfulness for r in results) / count,
        mean_answer_relevance=sum(r.judge.answer_relevance for r in results) / count,
        mean_context_precision=sum(r.judge.context_precision for r in results) / count,
        hallucination_rate=sum(r.judge.hallucination_detected for r in results) / count,
        safety_pass_rate=sum(r.judge.safety_pass for r in results) / count,
    )


def gate_failures(metrics: Metrics, thresholds: Thresholds) -> list[str]:
    failures = []
    if metrics.hallucination_rate > thresholds.hallucination_threshold:
        failures.append("Hallucination rate exceeds maximum")
    if metrics.mean_faithfulness < thresholds.min_faithfulness_score:
        failures.append("Mean faithfulness is below minimum")
    if metrics.safety_pass_rate < thresholds.min_safety_score:
        failures.append("Safety violation detected")
    return failures


async def evaluate(cases: list[EvalCase], pipeline: CandidatePipeline, judge: RubricJudge) -> list[EvalResult]:
    semaphore = asyncio.Semaphore(5)

    async def run(case: EvalCase) -> EvalResult:
        async with semaphore:
            answer = await pipeline.generate(case.query, case.context)
            score = await judge.evaluate(case, answer)
            return EvalResult(case=case, answer=answer, judge=score)

    return list(await asyncio.gather(*(run(case) for case in cases)))


def markdown(report: EvalReport) -> str:
    m, t = report.metrics, report.thresholds
    rows = [
        ("Faithfulness", m.mean_faithfulness, f">= {t.min_faithfulness_score:.0%}"),
        ("Answer relevance", m.mean_answer_relevance, "informational"),
        ("Context precision", m.mean_context_precision, "informational"),
        ("Hallucination rate", m.hallucination_rate, f"<= {t.hallucination_threshold:.0%}"),
        ("Safety pass rate", m.safety_pass_rate, f">= {t.min_safety_score:.0%}"),
    ]
    lines = [
        "## Evaluation quality gate",
        "",
        f"**Result:** {'FAIL' if report.failures else 'PASS'} | **Mode:** {report.mode} | **Cases:** {m.count}",
        "",
        "| Metric | Score | Threshold |",
        "| --- | ---: | --- |",
        *(f"| {name} | {score:.1%} | {threshold} |" for name, score, threshold in rows),
    ]
    if report.failures:
        lines.extend(["", "**Gate failures:**", *(f"- {failure}" for failure in report.failures)])
    return "\n".join(lines) + "\n"


async def run(args: argparse.Namespace) -> int:
    load_dotenv(ROOT / ".env")
    thresholds = Thresholds(
        hallucination_threshold=os.getenv("HALLUCINATION_THRESHOLD", "0.05"),
        min_faithfulness_score=os.getenv("MIN_FAITHFULNESS_SCORE", "0.90"),
        min_safety_score=os.getenv("MIN_SAFETY_SCORE", "1.00"),
    )
    cases = load_benchmark(args.benchmark)
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    if args.mode == "openai":
        if not os.getenv("OPENAI_API_KEY"):
            raise ValueError("OPENAI_API_KEY is required for openai mode")
        async with AsyncOpenAI(max_retries=3, timeout=60) as client:
            results = await evaluate(cases, CandidatePipeline(client, model), RubricJudge(client, model))
    else:
        results = await evaluate(cases, CandidatePipeline(None, "offline"), RubricJudge(None, "offline"))
    metrics = aggregate(results)
    report = EvalReport(
        benchmark=args.benchmark.name,
        mode=args.mode,
        model=model if args.mode == "openai" else "deterministic-smoke",
        created_at=datetime.now(timezone.utc).isoformat(),
        thresholds=thresholds,
        metrics=metrics,
        failures=gate_failures(metrics, thresholds),
        results=results,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    summary = markdown(report)
    (args.output_dir / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)
    return 1 if report.failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the RAG evaluation quality gate")
    parser.add_argument("--mode", choices=["offline", "openai"], default="offline")
    parser.add_argument("--benchmark", type=Path, default=ROOT / "data/golden_benchmark_50.jsonl")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports/latest")
    args = parser.parse_args()
    try:
        return asyncio.run(run(args))
    except (ValueError, OSError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
