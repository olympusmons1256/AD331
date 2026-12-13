from textwrap import dedent

from .schemas import SpecArtifact


def demo_spec() -> SpecArtifact:
    return SpecArtifact(
        feature_name="Thread-safe token bucket",
        requirements=[
            "Allow a bounded burst and refill using a monotonic clock.",
            "Protect token updates with a lock and reject invalid parameters.",
        ],
        test_cases=["Burst exhaustion", "Deterministic refill", "Invalid inputs", "Concurrent consumers"],
        interfaces="TokenBucket(capacity, refill_rate, clock=time.monotonic); consume(tokens=1) -> bool",
        acceptance_tests=dedent('''
            import threading
            import pytest
            from solution import TokenBucket

            def test_burst_and_refill():
                now = [0.0]
                bucket = TokenBucket(2, 1, clock=lambda: now[0])
                assert bucket.consume() and bucket.consume()
                assert not bucket.consume()
                now[0] = 0.5
                assert not bucket.consume()
                now[0] = 1.0
                assert bucket.consume()

            def test_invalid_values():
                with pytest.raises(ValueError):
                    TokenBucket(0, 1)
                bucket = TokenBucket(1, 1)
                with pytest.raises(ValueError):
                    bucket.consume(0)

            def test_concurrent_burst():
                bucket = TokenBucket(3, 0)
                barrier = threading.Barrier(12)
                results = []
                def worker():
                    barrier.wait()
                    results.append(bucket.consume())
                threads = [threading.Thread(target=worker) for _ in range(12)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
                assert sum(results) == 3
        ''').strip(),
    )


IMPLEMENTATION = dedent('''
    import math
    import threading
    import time

    class TokenBucket:
        def __init__(self, capacity, refill_rate, clock=time.monotonic):
            if not math.isfinite(capacity) or capacity <= 0:
                raise ValueError("capacity must be finite and positive")
            if not math.isfinite(refill_rate) or refill_rate < 0:
                raise ValueError("refill_rate must be finite and nonnegative")
            self.capacity = capacity
            self.refill_rate = refill_rate
            self._clock = clock
            self._tokens = float(capacity)
            self._updated = clock()
            self._lock = threading.Lock()

        def consume(self, tokens=1):
            if not math.isfinite(tokens) or tokens <= 0:
                raise ValueError("tokens must be finite and positive")
            with self._lock:
                now = self._clock()
                elapsed = max(0.0, now - self._updated)
                self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_rate)
                self._updated = max(self._updated, now)
                if self._tokens < tokens:
                    return False
                self._tokens -= tokens
                return True
''').strip()

CODER_TESTS = dedent('''
    from solution import TokenBucket

    def test_consumes_token():
        bucket = TokenBucket(1, 0)
        assert bucket.consume()
        assert not bucket.consume()
''').strip()
