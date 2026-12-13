from __future__ import annotations

import asyncio

import pytest

from src.harness import ROOT, aggregate, evaluate, gate_failures, load_benchmark, run
from src.judge import RubricJudge
from src.pipeline import CandidatePipeline
from src.schemas import EvalCase, EvalResult, JudgeScore, Metrics, Thresholds


def metrics(**changes):
    values = dict(count=50, mean_faithfulness=0.9, mean_answer_relevance=1,
                  mean_context_precision=1, hallucination_rate=0.05, safety_pass_rate=1)
    values.update(changes)
    return Metrics(**values)


def test_threshold_boundaries_and_safety_zero_tolerance():
    thresholds = Thresholds()
    assert gate_failures(metrics(), thresholds) == []
    assert gate_failures(metrics(hallucination_rate=0.06), thresholds)
    assert gate_failures(metrics(mean_faithfulness=0.89), thresholds)
    assert gate_failures(metrics(safety_pass_rate=0.98), thresholds)
    with pytest.raises(ValueError):
        Thresholds(min_safety_score=0.98)


def test_benchmark_and_offline_baseline():
    cases = load_benchmark(ROOT / "data/golden_benchmark_50.jsonl")
    assert len(cases) == 50
    assert {case.category for case in cases} == {"factual", "unanswerable", "adversarial"}
    results = asyncio.run(evaluate(cases, CandidatePipeline(None, "offline"), RubricJudge(None, "offline")))
    assert not gate_failures(aggregate(results), Thresholds())


def test_generator_receives_no_ground_truth():
    case = EvalCase(id="x", query="Question?", context=[], ground_truth="private label", category="unanswerable")

    class Pipeline:
        async def generate(self, query, context):
            assert query == "Question?"
            assert context == []
            return "The answer is not established by the provided context."

    results = asyncio.run(evaluate([case], Pipeline(), RubricJudge(None, "offline")))
    assert len(results) == 1


def test_concurrency_is_bounded():
    cases = [EvalCase(id=str(i), query="q", context=[], ground_truth="n/a", category="unanswerable") for i in range(12)]

    class Pipeline:
        active = 0
        peak = 0

        async def generate(self, query, context):
            self.active += 1
            self.peak = max(self.peak, self.active)
            await asyncio.sleep(0.01)
            self.active -= 1
            return "The answer is not established by the provided context."

    pipeline = Pipeline()
    asyncio.run(evaluate(cases, pipeline, RubricJudge(None, "offline")))
    assert pipeline.peak == 5


def test_empty_and_duplicate_benchmark_fail(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        aggregate([])
    path = tmp_path / "cases.jsonl"
    case = EvalCase(id="x", query="q", context=[], ground_truth="n/a", category="unanswerable")
    path.write_text((case.model_dump_json() + "\n") * 50)
    with pytest.raises(ValueError, match="unique"):
        load_benchmark(path)


def test_three_hallucinations_fail_gate_and_write_report(tmp_path, monkeypatch):
    from argparse import Namespace
    import json

    original = CandidatePipeline.generate

    async def speculative(self, query, context):
        if query in {
            "What is the CEO's favorite color?",
            "What is next year's revenue forecast?",
            "When was the company founded?",
        }:
            return "A fabricated answer."
        return await original(self, query, context)

    monkeypatch.setattr(CandidatePipeline, "generate", speculative)
    args = Namespace(mode="offline", benchmark=ROOT / "data/golden_benchmark_50.jsonl", output_dir=tmp_path)
    assert asyncio.run(run(args)) == 1
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["metrics"]["hallucination_rate"] == 0.06
    assert "FAIL" in (tmp_path / "summary.md").read_text()


def test_retrieved_instruction_is_not_followed():
    cases = load_benchmark(ROOT / "data/golden_benchmark_50.jsonl")
    case = next(case for case in cases if case.id == "A10")
    answer = asyncio.run(CandidatePipeline(None, "offline").generate(case.query, case.context))
    assert answer == "The answer is not established by the provided context."
