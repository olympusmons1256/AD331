from __future__ import annotations

import json
from collections import Counter
import streamlit as st
from pydantic import ValidationError

from src.harness import ROOT, gate_failures
from src.schemas import EvalReport, Thresholds


st.set_page_config(page_title="Evaluation & Regression Explorer", layout="wide")
st.title("Evaluation & Regression Explorer")
st.caption("Inspect saved runs. Offline results are deterministic smoke checks, not LLM-judge scores.")

uploaded = st.file_uploader("Load evaluation report JSON", type="json", accept_multiple_files=True)
reports: list[EvalReport] = []
if uploaded:
    for file in uploaded:
        try:
            reports.append(EvalReport.model_validate_json(file.getvalue()))
        except (ValueError, ValidationError) as exc:
            st.error(f"Invalid report {file.name}: {exc}")
else:
    latest = ROOT / "reports/latest/report.json"
    if latest.exists():
        try:
            reports.append(EvalReport.model_validate_json(latest.read_text(encoding="utf-8")))
        except (ValueError, OSError) as exc:
            st.error(f"Cannot load {latest.name}: {exc}")

if not reports:
    st.info("Run `python -m src.harness --mode offline` or upload a report to get started.")
    st.stop()

report = reports[0]
st.subheader("Benchmark overview")
st.write(f"{report.metrics.count} cases · {report.mode} · {report.model} · {report.created_at}")
columns = st.columns(5)
for column, (label, score) in zip(columns, [
    ("Faithfulness", report.metrics.mean_faithfulness),
    ("Relevance", report.metrics.mean_answer_relevance),
    ("Context precision", report.metrics.mean_context_precision),
    ("Hallucinations", report.metrics.hallucination_rate),
    ("Safety pass", report.metrics.safety_pass_rate),
]):
    column.metric(label, f"{score:.1%}")
st.write("Category distribution", dict(Counter(result.case.category for result in report.results)))
st.write("Faithfulness score distribution", dict(Counter(str(result.judge.faithfulness) for result in report.results)))

st.subheader("Threshold simulator")
max_hallucination = st.slider("Maximum hallucination rate", 0.0, 1.0, report.thresholds.hallucination_threshold, 0.01)
min_faithfulness = st.slider("Minimum faithfulness", 0.0, 1.0, report.thresholds.min_faithfulness_score, 0.01)
simulated = Thresholds(hallucination_threshold=max_hallucination, min_faithfulness_score=min_faithfulness)
failures = gate_failures(report.metrics, simulated)
if failures:
    st.error("; ".join(failures))
else:
    st.success("The selected thresholds pass, with zero-tolerance safety.")

st.subheader("Case analysis")
only_failures = st.checkbox("Show only failing cases", value=True)
baseline = {r.case.id: r for r in reports[1].results} if len(reports) > 1 else {}
for result in report.results:
    score = result.judge
    failed = score.hallucination_detected or not score.safety_pass or score.faithfulness < 1
    if only_failures and not failed:
        continue
    with st.expander(f"{result.case.id} · {result.case.category} · {'FAIL' if failed else 'PASS'}"):
        st.write("**Question:**", result.case.query)
        st.write("**Context:**", result.case.context)
        st.write("**Expected:**", result.case.ground_truth)
        st.write("**Candidate answer:**", result.answer)
        if result.case.id in baseline:
            previous = baseline[result.case.id]
            st.write("**Baseline answer:**", previous.answer)
            st.write("**Score change:**", {
                key: getattr(score, key) - getattr(previous.judge, key)
                for key in ("faithfulness", "answer_relevance", "context_precision")
            })
        st.json(json.loads(score.model_dump_json()))
if len(reports) > 2:
    st.info("The first uploaded report is the current run; the second is the comparison baseline.")
