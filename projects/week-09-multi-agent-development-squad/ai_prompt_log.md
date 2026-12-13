# AI Prompt and Audit

## Assignment request

The assignment requested a three-agent product-specification, coding, and QA squad that exchanges typed artifacts, runs generated pytest suites in isolation, revises failures, and stops after four attempts. It also requested an interactive timeline, an intentional first-attempt bug, and a containerized deployment option.

## Review and corrections

1. **Untrusted code execution:** Running generated Python directly on the host or treating a temporary directory as a sandbox would expose the host. The runner instead uses a fresh non-root, networkless Docker container with a read-only root filesystem, resource limits, an isolated work directory, and a timeout. Containers still share a kernel or VM and are not a complete security boundary.
2. **Resource exhaustion and cleanup:** A timeout alone can leave a Docker container running, and unbounded captured output can exhaust host memory. The runner force-removes its uniquely named timed-out container and drains output into bounded buffers. Cleanup failures are reported.
3. **Self-approval:** A coder can write weak tests that match its own bug. The spec agent produces separate acceptance tests withheld from the coder's initial context, and QA checks real process exit and test counts rather than trusting a model's claim. Tests can still be tampered with in-process, and the same model can share biases across roles; this is not an independent security audit.
4. **False passes and context growth:** Zero collected tests, failures, and skipped tests cannot pass the review. The coder receives the spec summary and only the latest QA report, not a growing message transcript.
5. **Unbounded retries:** The orchestrator permits at most four attempts and explicitly returns `MAX_CYCLES_EXCEEDED` after a final rejection. The injected demo bug demonstrates a failed first pass and successful second pass.
6. **Docker socket privilege:** Containerizing the web app requires access to a Docker daemon for nested sandbox creation. The optional profile mounts the host socket and therefore grants substantial host control to the app; it is opt-in and localhost-only, not a production deployment pattern.
