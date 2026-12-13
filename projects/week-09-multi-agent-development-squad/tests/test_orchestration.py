import pytest

from src.agents.coder_agent import CoderAgent
from src.agents.reviewer_agent import ReviewerAgent
from src.agents.spec_agent import SpecAgent
from src.demo import demo_spec
from src.orchestrator import Orchestrator
from src.sandbox import SandboxResult
from src.schemas import CodeArtifact


class SequenceSandbox:
    def __init__(self, results):
        self.results = iter(results)
        self.calls = 0

    def run(self, spec, code):
        self.calls += 1
        return next(self.results)


async def no_event(kind, data):
    pass


@pytest.mark.asyncio
async def test_failure_is_repaired_and_reported():
    sandbox = SequenceSandbox([
        SandboxResult(1, 4, 1, 0, "assertion failed"),
        SandboxResult(0, 4, 0, 0, "all passed"),
    ])
    events = []

    async def emit(kind, data):
        events.append((kind, data))

    squad = Orchestrator(SpecAgent(None, "demo"), CoderAgent(None, "demo", True), ReviewerAgent(sandbox))
    result = await squad.run("Build a token bucket", emit)
    assert result.status == "PASSED"
    assert [report.status for report in result.reports] == ["NEEDS_REVISION", "PASSED"]
    assert sandbox.calls == 2
    assert [data["iteration"] for kind, data in events if kind == "review"] == [1, 2]
    assert "acceptance_tests" not in next(data for kind, data in events if kind == "spec")


@pytest.mark.asyncio
async def test_iteration_limit_is_deterministic():
    sandbox = SequenceSandbox([SandboxResult(1, 2, 1, 0, "failed")] * 4)
    squad = Orchestrator(SpecAgent(None, "demo"), CoderAgent(None, "demo"), ReviewerAgent(sandbox))
    result = await squad.run("token bucket", no_event)
    assert result.status == "MAX_CYCLES_EXCEEDED"
    assert result.reports[-1].status == "MAX_CYCLES_EXCEEDED"
    assert sandbox.calls == 4


@pytest.mark.asyncio
@pytest.mark.parametrize("result", [
    SandboxResult(0, 0, 0, 0, "no tests"),
    SandboxResult(0, 1, 0, 1, "skipped"),
    SandboxResult(1, 1, 1, 0, "failed"),
])
async def test_reviewer_does_not_accept_empty_skipped_or_failed_runs(result):
    reviewer = ReviewerAgent(SequenceSandbox([result]))
    code = await CoderAgent(None, "demo").create(demo_spec(), 1, None)
    report = await reviewer.review(demo_spec(), code)
    assert report.status == "NEEDS_REVISION"
    assert not report.tests_passed


@pytest.mark.asyncio
async def test_reviewer_rejects_restricted_import_before_execution():
    sandbox = SequenceSandbox([])
    code = CodeArtifact(implementation_code="import subprocess", test_code="def test_ok(): pass", iteration=1)
    report = await ReviewerAgent(sandbox).review(demo_spec(), code)
    assert report.status == "NEEDS_REVISION"
    assert "Restricted import" in report.execution_output
    assert sandbox.calls == 0


@pytest.mark.asyncio
async def test_demo_rejects_unsupported_request_and_invalid_iteration_bound():
    with pytest.raises(ValueError, match="token bucket"):
        await SpecAgent(None, "demo").create("build a calculator")
    with pytest.raises(ValueError, match="between 1 and 4"):
        Orchestrator(SpecAgent(None, "demo"), CoderAgent(None, "demo"), ReviewerAgent(SequenceSandbox([])), 5)
