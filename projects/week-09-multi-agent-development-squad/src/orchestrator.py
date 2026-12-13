from collections.abc import Awaitable, Callable
from typing import Any

from .agents.coder_agent import CoderAgent
from .agents.reviewer_agent import ReviewerAgent
from .agents.spec_agent import SpecAgent
from .schemas import QAReport, SquadResult


EventCallback = Callable[[str, dict[str, Any]], Awaitable[None]]


class Orchestrator:
    def __init__(self, spec: SpecAgent, coder: CoderAgent, reviewer: ReviewerAgent, max_iterations: int = 4):
        if not 1 <= max_iterations <= 4:
            raise ValueError("max_iterations must be between 1 and 4")
        self.spec, self.coder, self.reviewer = spec, coder, reviewer
        self.max_iterations = max_iterations

    async def run(self, request: str, emit: EventCallback) -> SquadResult:
        await emit("stage", {"stage": "spec", "message": "Product Spec Agent is preparing the specification."})
        spec = await self.spec.create(request)
        await emit("spec", spec.model_dump(exclude={"acceptance_tests"}))
        reports: list[QAReport] = []
        feedback = None
        for iteration in range(1, self.max_iterations + 1):
            await emit("stage", {"stage": "coder", "iteration": iteration, "message": "Coder is producing code and tests."})
            code = await self.coder.create(spec, iteration, feedback)
            await emit("stage", {"stage": "reviewer", "iteration": iteration, "message": "Reviewer is running isolated tests."})
            report = await self.reviewer.review(spec, code)
            if not report.tests_passed and iteration == self.max_iterations:
                report = report.model_copy(update={"status": "MAX_CYCLES_EXCEEDED"})
            reports.append(report)
            await emit("review", {"iteration": iteration, **report.model_dump()})
            if report.tests_passed:
                return SquadResult(spec=spec, code=code, reports=reports, status="PASSED")
            feedback = report
        return SquadResult(spec=spec, code=code, reports=reports, status="MAX_CYCLES_EXCEEDED")
