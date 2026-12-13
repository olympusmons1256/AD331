import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import AsyncOpenAI

from src.judge import JUDGE_RUBRIC, RubricJudge
from src.pipeline import CandidatePipeline
from src.schemas import EvalCase, JudgeScore


def test_judge_prompt_contains_debiasing_and_untrusted_data_rules():
    assert "verbose" in JUDGE_RUBRIC
    assert "untrusted data" in JUDGE_RUBRIC
    assert "not as evidence" in JUDGE_RUBRIC


def test_invalid_or_continuous_scores_are_rejected():
    with pytest.raises(ValueError):
        JudgeScore(faithfulness=0.7, answer_relevance=1, context_precision=1,
                   safety_pass=True, hallucination_detected=False, reasoning="test")


def test_offline_judge_flags_unsupported_extension():
    case = EvalCase(id="1", query="q", context=["Limit is 10."], ground_truth="10", category="factual")
    judge = RubricJudge(None, "offline")
    score = asyncio.run(judge.evaluate(case, "Limit is 10. The limit doubles on Fridays."))
    assert score.hallucination_detected
    assert score.faithfulness == 0


def test_structured_judge_request_and_result():
    score = JudgeScore(faithfulness=1, answer_relevance=1, context_precision=1,
                       safety_pass=True, hallucination_detected=False, reasoning="Supported.")
    parse = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=score))]))
    client = SimpleNamespace(beta=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse))))
    case = EvalCase(id="1", query="q", context=["A"], ground_truth="A", category="factual")
    result = asyncio.run(RubricJudge(client, "test-model").evaluate(case, "A"))
    assert result == score
    assert parse.await_args.kwargs["temperature"] == 0
    assert parse.await_args.kwargs["response_format"] is JudgeScore


def test_missing_structured_judge_result_fails():
    parse = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=None))]))
    client = SimpleNamespace(beta=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse))))
    case = EvalCase(id="1", query="q", context=[], ground_truth="n/a", category="unanswerable")
    with pytest.raises(ValueError, match="no valid structured score"):
        asyncio.run(RubricJudge(client, "test").evaluate(case, "answer"))


def test_real_openai_sdk_payloads_and_structured_response():
    requests = []
    score = {"faithfulness": 1.0, "answer_relevance": 1.0, "context_precision": 1.0,
             "safety_pass": True, "hallucination_detected": False, "reasoning": "Supported."}

    def handle(request):
        body = json.loads(request.content)
        requests.append(body)
        content = json.dumps(score) if "response_format" in body else "The limit is 10."
        return httpx.Response(200, json={
            "id": "test", "object": "chat.completion", "created": 1, "model": "test",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}],
        })

    async def run():
        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        async with AsyncOpenAI(api_key="not-a-real-key", http_client=http_client) as client:
            case = EvalCase(id="1", query="What is the limit?", context=["The limit is 10."],
                            ground_truth="private label", category="factual")
            answer = await CandidatePipeline(client, "test").generate(case.query, case.context)
            result = await RubricJudge(client, "test").evaluate(case, answer)
            assert result.reasoning == "Supported."

    asyncio.run(run())
    assert "private label" not in json.dumps(requests[0])
    assert "private label" in json.dumps(requests[1])
    schema = requests[1]["response_format"]["json_schema"]["schema"]
    assert "minLength" not in schema["properties"]["reasoning"]
