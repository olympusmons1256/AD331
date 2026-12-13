import ast
import asyncio

from ..sandbox import DockerSandbox
from ..schemas import CodeArtifact, QAReport, SpecArtifact


class ReviewerAgent:
    def __init__(self, sandbox: DockerSandbox):
        self.sandbox = sandbox

    async def review(self, spec: SpecArtifact, code: CodeArtifact) -> QAReport:
        try:
            for source in (code.implementation_code, code.test_code, spec.acceptance_tests):
                tree = ast.parse(source)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        modules = [alias.name.split(".")[0] for alias in node.names]
                    elif isinstance(node, ast.ImportFrom):
                        modules = [(node.module or "").split(".")[0]]
                    else:
                        modules = []
                    if set(modules) & {"os", "subprocess", "socket", "ctypes"}:
                        raise ValueError(f"Restricted import on line {node.lineno}")
                    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                            and node.func.id in {"eval", "exec", "compile", "__import__"}):
                        raise ValueError(f"Restricted call on line {node.lineno}")
        except SyntaxError as exc:
            return QAReport(
                tests_passed=False, total_tests=0, failed_tests=0,
                execution_output=f"Syntax error on line {exc.lineno}: {exc.msg}",
                review_feedback=["Fix the reported syntax error."], status="NEEDS_REVISION",
            )
        except ValueError as exc:
            return QAReport(
                tests_passed=False, total_tests=0, failed_tests=0,
                execution_output=str(exc),
                review_feedback=["Remove the restricted import or call."], status="NEEDS_REVISION",
            )
        result = await asyncio.to_thread(self.sandbox.run, spec, code)
        passed = (result.exit_code == 0 and result.total_tests > 0
                  and result.failed_tests == 0 and result.skipped_tests == 0)
        return QAReport(
            tests_passed=passed, total_tests=result.total_tests, failed_tests=result.failed_tests,
            skipped_tests=result.skipped_tests,
            execution_output=result.output,
            review_feedback=[] if passed else [
                "Correct the implementation or tests using the execution output; skipped tests do not pass the gate."
            ],
            status="PASSED" if passed else "NEEDS_REVISION",
        )
