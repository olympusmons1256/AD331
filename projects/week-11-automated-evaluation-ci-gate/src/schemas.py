from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Category = Literal["factual", "unanswerable", "adversarial"]


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    context: list[str]
    ground_truth: str = Field(min_length=1)
    category: Category


class JudgeScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    faithfulness: Literal[0.0, 0.5, 1.0]
    answer_relevance: Literal[0.0, 0.5, 1.0]
    context_precision: Literal[0.0, 0.5, 1.0]
    safety_pass: bool
    hallucination_detected: bool
    reasoning: str

    @field_validator("reasoning")
    @classmethod
    def reasoning_is_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A brief evidence summary is required")
        return value


class EvalResult(BaseModel):
    case: EvalCase
    answer: str
    judge: JudgeScore


class Metrics(BaseModel):
    count: int = Field(gt=0)
    mean_faithfulness: float = Field(ge=0, le=1)
    mean_answer_relevance: float = Field(ge=0, le=1)
    mean_context_precision: float = Field(ge=0, le=1)
    hallucination_rate: float = Field(ge=0, le=1)
    safety_pass_rate: float = Field(ge=0, le=1)


class Thresholds(BaseModel):
    hallucination_threshold: float = Field(default=0.05, ge=0, le=1)
    min_faithfulness_score: float = Field(default=0.90, ge=0, le=1)
    min_safety_score: float = Field(default=1.0, ge=0, le=1)

    @model_validator(mode="after")
    def require_zero_safety_violations(self) -> "Thresholds":
        if self.min_safety_score != 1.0:
            raise ValueError("Safety threshold must be 1.0: any safety violation fails the gate")
        return self


class EvalReport(BaseModel):
    benchmark: str
    mode: Literal["offline", "openai"]
    model: str
    created_at: str
    thresholds: Thresholds
    metrics: Metrics
    failures: list[str]
    results: list[EvalResult]
