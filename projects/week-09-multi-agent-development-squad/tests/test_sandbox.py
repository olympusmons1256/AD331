import os
import asyncio

import pytest

from src.demo import demo_spec
from src.sandbox import DockerSandbox
from src.schemas import CodeArtifact


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DOCKER_TESTS") != "1", reason="Set RUN_DOCKER_TESTS=1 after building the sandbox image"
)


def artifact(test_code):
    return CodeArtifact(implementation_code="VALUE = 1", test_code=test_code, iteration=1)


def test_isolated_container_restricts_host_network_files_and_environment(monkeypatch):
    monkeypatch.setenv("WEEK09_ISOLATION_SENTINEL", "host-only-value")
    code = artifact('''
import os
import socket
import pytest
def test_isolation():
    assert "WEEK09_ISOLATION_SENTINEL" not in os.environ
    assert not os.path.exists("/Users")
    with pytest.raises(OSError):
        open("/opt/escape-check", "w")
    with socket.socket() as sock:
        sock.settimeout(1)
        with pytest.raises(OSError):
            sock.connect(("1.1.1.1", 53))
''')
    spec = demo_spec().model_copy(update={"acceptance_tests": "def test_acceptance(): assert True"})
    result = DockerSandbox().run(spec, code)
    assert result.exit_code == 0, result.output
    assert result.total_tests == 2
    assert result.failed_tests == 0


def test_timeout_stops_container():
    code = artifact("import time\ndef test_forever():\n    time.sleep(60)")
    spec = demo_spec().model_copy(update={"acceptance_tests": "def test_acceptance(): assert True"})
    result = DockerSandbox(timeout=3).run(spec, code)
    assert result.exit_code == 124
    assert "timed out" in result.output


def test_real_failures_report_counts():
    code = artifact("def test_failure():\n    assert False")
    spec = demo_spec().model_copy(update={"acceptance_tests": "def test_acceptance(): assert True"})
    result = DockerSandbox().run(spec, code)
    assert result.exit_code == 1
    assert result.total_tests == 2 and result.failed_tests == 1
    assert "test_failure" in result.output


def test_real_injected_bug_is_repaired():
    from src.agents.coder_agent import CoderAgent
    from src.agents.reviewer_agent import ReviewerAgent
    from src.agents.spec_agent import SpecAgent
    from src.orchestrator import Orchestrator

    async def run():
        async def emit(kind, data):
            pass

        squad = Orchestrator(SpecAgent(None, "demo"), CoderAgent(None, "demo", True), ReviewerAgent(DockerSandbox()))
        return await squad.run("Build a token bucket", emit)

    result = asyncio.run(run())
    assert result.status == "PASSED"
    assert [report.status for report in result.reports] == ["NEEDS_REVISION", "PASSED"]
