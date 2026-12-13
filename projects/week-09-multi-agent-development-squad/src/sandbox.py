from __future__ import annotations

import json
import subprocess
import threading
import uuid
from dataclasses import dataclass

from .schemas import CodeArtifact, SpecArtifact


class SandboxError(RuntimeError):
    pass


@dataclass(frozen=True)
class SandboxResult:
    exit_code: int
    total_tests: int
    failed_tests: int
    skipped_tests: int
    output: str


class DockerSandbox:
    def __init__(self, image: str = "ad331-week09-sandbox:latest", timeout: int = 10):
        self.image = image
        self.timeout = timeout

    def run(self, spec: SpecArtifact, code: CodeArtifact) -> SandboxResult:
        name = f"ad331-week09-run-{uuid.uuid4().hex}"
        command = [
            "docker", "run", "--rm", "-i", "--pull=never", "--name", name,
            "--network", "none", "--read-only", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--pids-limit", "64",
            "--memory", "256m", "--cpus", "1", "--user", "65534:65534",
            "--tmpfs", "/work:rw,nosuid,nodev,noexec,size=16m,mode=1777",
            "--workdir", "/work", self.image,
        ]
        payload = json.dumps({
            "implementation": code.implementation_code,
            "coder_tests": code.test_code,
            "acceptance_tests": spec.acceptance_tests,
        })
        try:
            process = subprocess.Popen(
                command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
        except OSError as exc:
            raise SandboxError(f"Could not start Docker: {exc}") from exc

        assert process.stdin and process.stdout and process.stderr
        captured: dict[str, bytearray] = {"stdout": bytearray(), "stderr": bytearray()}
        truncated = {"stdout": False, "stderr": False}

        def drain(stream, key: str) -> None:
            while chunk := stream.read(8192):
                remaining = max(0, 30000 - len(captured[key]))
                captured[key].extend(chunk[:remaining])
                if len(chunk) > remaining:
                    truncated[key] = True

        def send() -> None:
            try:
                process.stdin.write(payload.encode("utf-8"))
                process.stdin.close()
            except (BrokenPipeError, OSError):
                pass

        threads = [
            threading.Thread(target=drain, args=(process.stdout, "stdout"), daemon=True),
            threading.Thread(target=drain, args=(process.stderr, "stderr"), daemon=True),
            threading.Thread(target=send, daemon=True),
        ]
        for thread in threads:
            thread.start()
        try:
            process.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            try:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True, text=True, timeout=10, check=True)
            except (subprocess.SubprocessError, OSError) as cleanup_error:
                raise SandboxError(f"Sandbox timed out and cleanup failed for {name}: {cleanup_error}") from cleanup_error
            return SandboxResult(124, 0, 0, 0, f"Sandbox timed out after {self.timeout} seconds.")
        finally:
            for thread in threads:
                thread.join(timeout=2)
        if process.returncode != 0:
            error = captured["stderr"].decode("utf-8", errors="replace")
            raise SandboxError(f"Docker sandbox failed ({process.returncode}): {error[:2000]}")
        if truncated["stdout"]:
            raise SandboxError("Sandbox output exceeded the limit.")
        try:
            data = json.loads(captured["stdout"])
            result = SandboxResult(
                exit_code=int(data["exit_code"]), total_tests=int(data["total_tests"]),
                failed_tests=int(data["failed_tests"]), skipped_tests=int(data["skipped_tests"]),
                output=str(data["output"])[:10000],
            )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise SandboxError("Sandbox returned an invalid result.") from exc
        if (result.total_tests < 0 or result.failed_tests < 0 or result.skipped_tests < 0
                or result.failed_tests + result.skipped_tests > result.total_tests):
            raise SandboxError("Sandbox returned invalid test counts.")
        return result
