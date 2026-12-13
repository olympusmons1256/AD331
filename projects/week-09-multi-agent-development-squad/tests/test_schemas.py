import pytest
from pydantic import ValidationError

from src.demo import demo_spec
from src.schemas import CodeArtifact, QAReport, SpecArtifact


def test_spec_round_trip():
    original = demo_spec()
    assert SpecArtifact.model_validate_json(original.model_dump_json()) == original


def test_invalid_artifacts_rejected():
    with pytest.raises(ValidationError):
        SpecArtifact(feature_name="", requirements=[], test_cases=[], interfaces="", acceptance_tests="")
    with pytest.raises(ValidationError):
        CodeArtifact(implementation_code="pass", test_code="pass", iteration=5)
    with pytest.raises(ValidationError):
        QAReport(tests_passed=True, total_tests=0, failed_tests=0, execution_output="", review_feedback=[], status="PASSED")
