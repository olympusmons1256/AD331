import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main():
    data = json.load(sys.stdin)
    work = Path("/work")
    (work / "solution.py").write_text(data["implementation"], encoding="utf-8")
    (work / "test_solution.py").write_text(data["coder_tests"], encoding="utf-8")
    (work / "test_acceptance.py").write_text(data["acceptance_tests"], encoding="utf-8")
    env = {"PATH": os.environ["PATH"], "HOME": "/work", "PYTHONPATH": "/work",
           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    with (work / "output.txt").open("w+b") as output:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "--junitxml=/work/results.xml", "test_solution.py", "test_acceptance.py"],
            cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            check=False,
        )
        output.seek(0)
        text = output.read(10000).decode("utf-8", errors="replace")
    total = failed = skipped = 0
    try:
        root = ET.parse(work / "results.xml").getroot()
        suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
        total = sum(int(suite.get("tests", "0")) for suite in suites)
        failed = sum(int(suite.get("failures", "0")) + int(suite.get("errors", "0")) for suite in suites)
        skipped = sum(int(suite.get("skipped", "0")) for suite in suites)
    except (OSError, ET.ParseError, ValueError):
        text += "\nCould not read the pytest result report."
    print(json.dumps({"exit_code": result.returncode, "total_tests": total,
                      "failed_tests": failed, "skipped_tests": skipped, "output": text}))


if __name__ == "__main__":
    main()
