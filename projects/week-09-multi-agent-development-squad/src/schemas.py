from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Artifact(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SpecArtifact(Artifact):
    feature_name: str = Field(min_length=1, max_length=200)
    requirements: list[str] = Field(min_length=1, max_length=30)
    test_cases: list[str] = Field(min_length=1, max_length=30)
    interfaces: str = Field(min_length=1, max_length=4000)
    acceptance_tests: str = Field(min_length=1, max_length=30000)


class CodeDraft(Artifact):
    implementation_code: str = Field(min_length=1, max_length=60000)
    test_code: str = Field(min_length=1, max_length=30000)


class CodeArtifact(CodeDraft):
    iteration: int = Field(ge=1, le=4)


class QAReport(Artifact):
    tests_passed: bool
    total_tests: int = Field(ge=0)
    failed_tests: int = Field(ge=0)
    skipped_tests: int = Field(default=0, ge=0)
    execution_output: str = Field(max_length=12000)
    review_feedback: list[str] = Field(max_length=20)
    status: Literal["PASSED", "NEEDS_REVISION", "MAX_CYCLES_EXCEEDED"]

    @model_validator(mode="after")
    def validate_result(self):
        if self.failed_tests + self.skipped_tests > self.total_tests:
            raise ValueError("failed and skipped counts cannot exceed total tests")
        if self.tests_passed != (self.status == "PASSED"):
            raise ValueError("test result and status must agree")
        if self.tests_passed and (self.total_tests == 0 or self.failed_tests or self.skipped_tests):
            raise ValueError("passing reports require executed tests with no failures or skips")
        return self


class SquadResult(Artifact):
    spec: SpecArtifact
    code: CodeArtifact
    reports: list[QAReport]
    status: Literal["PASSED", "MAX_CYCLES_EXCEEDED"]
