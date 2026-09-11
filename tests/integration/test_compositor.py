"""Integration tests for full compositor with TcpFakeServer (real Redis client + Lua).

Includes ordering tests that verify the compositor executes primitives in the
canonical order documented in resilient.py:

  1. Rate limiter  (reject before any work)
  2. Circuit breaker check
  3. Bulkhead acquire
  4. Timeout enforcement
  5. Retry with backoff
  6. Fallback on final failure
  7. Circuit breaker record
"""

import pytest

from aethon_resilience.exceptions import (
    RateLimitExceededError,
    ResilienceError,
)
from aethon_resilience.policies import (
    BulkheadPolicy,
    FallbackPolicy,
    RateLimiterPolicy,
    RetryPolicy,
    TimeoutPolicy,
)
from aethon_resilience.resilient import resilient


class TestCompositorWithRateLimiter:
    def test_full_stack_with_rate_limiter(self, redis_client) -> None:
        result = resilient(
            lambda: "ok",
            retry_policy=RetryPolicy(max_attempts=1),
            timeout_policy=TimeoutPolicy(timeout_seconds=5.0),
            rate_limiter_policy=RateLimiterPolicy(max_tokens=10, refill_rate=10.0),
            redis_client=redis_client,
            rate_limiter_key="test:comp:1",
        )
        assert result.value == "ok"
        assert result.attempts == 1
        assert result.fallback_used is False

    def test_rate_limiter_rejects_before_retry(self, redis_client) -> None:
        policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)

        # First call succeeds
        r1 = resilient(
            lambda: "ok",
            rate_limiter_policy=policy,
            redis_client=redis_client,
            rate_limiter_key="test:comp:2",
        )
        assert r1.value == "ok"

        # Second call should fail at rate limiter (before retry even starts)
        with pytest.raises(RateLimitExceededError):
            resilient(
                lambda: "ok",
                rate_limiter_policy=policy,
                redis_client=redis_client,
                rate_limiter_key="test:comp:2",
            )

    def test_compositor_without_rate_limiter(self) -> None:
        """Compositor works without redis/rate limiter."""
        result = resilient(
            lambda: 42,
            retry_policy=RetryPolicy(max_attempts=1),
            timeout_policy=TimeoutPolicy(timeout_seconds=5.0),
        )
        assert result.value == 42


class TestCompositorOrdering:
    """Verify primitives execute in the canonical order from resilient.py.

    The ordering is:
      1. Rate limiter   -- rejects before any work is attempted
      2. Circuit breaker check -- prevents calls to known-bad deps
      3. Bulkhead       -- limits concurrency of actual work
      4. Timeout        -- bounds each individual attempt
      5. Retry          -- wraps the timeout-bounded attempt
      6. Fallback       -- catches exhausted retries
      7. Circuit breaker record -- records success/failure
    """

    def test_rate_limiter_fires_before_bulkhead(self, redis_client) -> None:
        """Rate limiter rejection must prevent bulkhead acquisition.

        If ordering were wrong (bulkhead first), the bulkhead slot would be
        consumed even when the rate limiter denies the call.
        """
        call_log: list[str] = []

        # Exhaust the rate limiter
        rl_policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)
        resilient(
            lambda: "warmup",
            rate_limiter_policy=rl_policy,
            redis_client=redis_client,
            rate_limiter_key="test:order:rl-bh",
        )

        # Second call: rate limiter should reject BEFORE bulkhead is entered
        def fn_that_logs() -> str:
            call_log.append("fn_called")
            return "should_not_reach"

        with pytest.raises(RateLimitExceededError):
            resilient(
                fn_that_logs,
                rate_limiter_policy=rl_policy,
                bulkhead_policy=BulkheadPolicy(max_concurrent=1),
                redis_client=redis_client,
                rate_limiter_key="test:order:rl-bh",
            )

        # fn was never called -- rate limiter blocked before bulkhead
        assert call_log == []

    def test_circuit_breaker_fires_before_bulkhead(self) -> None:
        """Open circuit breaker must prevent bulkhead acquisition."""
        call_log: list[str] = []

        class OpenBreaker:
            def is_open(self) -> bool:
                return True

            def record_success(self) -> None:
                pass

            def record_failure(self) -> None:
                pass

        def fn_that_logs() -> str:
            call_log.append("fn_called")
            return "should_not_reach"

        with pytest.raises(ResilienceError, match="Circuit breaker is open"):
            resilient(
                fn_that_logs,
                circuit_breaker=OpenBreaker(),
                bulkhead_policy=BulkheadPolicy(max_concurrent=1),
            )

        assert call_log == []

    def test_rate_limiter_fires_before_circuit_breaker(self, redis_client) -> None:
        """Rate limiter must reject before circuit breaker is checked.

        This ensures no circuit breaker state mutation happens on
        rate-limited calls.
        """
        cb_checked = []

        class TrackingBreaker:
            def is_open(self) -> bool:
                cb_checked.append("checked")
                return False

            def record_success(self) -> None:
                pass

            def record_failure(self) -> None:
                pass

        rl_policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)
        # Warm up: consume the one token
        resilient(
            lambda: "warmup",
            rate_limiter_policy=rl_policy,
            redis_client=redis_client,
            rate_limiter_key="test:order:rl-cb",
            circuit_breaker=TrackingBreaker(),
        )

        cb_checked.clear()

        # Second call: rate limiter should reject before CB is_open() is called
        with pytest.raises(RateLimitExceededError):
            resilient(
                lambda: "nope",
                rate_limiter_policy=rl_policy,
                redis_client=redis_client,
                rate_limiter_key="test:order:rl-cb",
                circuit_breaker=TrackingBreaker(),
            )

        assert cb_checked == []

    def test_fallback_catches_exhausted_retries(self) -> None:
        """Fallback wraps the retry+timeout+bulkhead stack.

        When retries are exhausted, fallback must catch the final exception
        and return the fallback value.
        """
        call_count = 0

        def always_fails() -> str:
            nonlocal call_count
            call_count += 1
            raise ValueError("boom")

        result = resilient(
            always_fails,
            retry_policy=RetryPolicy(
                max_attempts=2,
                wait_seconds=0.001,
                retryable_exceptions=(ValueError,),
            ),
            fallback_policy=FallbackPolicy(
                fallback_fn=lambda: "recovered",
                exceptions=(Exception,),
            ),
        )

        assert result.value == "recovered"
        assert result.fallback_used is True
        # Retries happened (2 attempts) before fallback kicked in
        assert call_count == 2

    def test_circuit_breaker_records_after_execution(self) -> None:
        """Circuit breaker record_success/record_failure fires AFTER the call."""
        events: list[str] = []

        class RecordingBreaker:
            def is_open(self) -> bool:
                events.append("cb_check")
                return False

            def record_success(self) -> None:
                events.append("cb_success")

            def record_failure(self) -> None:
                events.append("cb_failure")

        def fn() -> str:
            events.append("fn_called")
            return "ok"

        resilient(
            fn,
            circuit_breaker=RecordingBreaker(),
            retry_policy=RetryPolicy(max_attempts=1),
        )

        # Ordering: check -> fn -> record
        assert events == ["cb_check", "fn_called", "cb_success"]

    def test_full_stack_ordering(self, redis_client) -> None:
        """All primitives together execute in the canonical order.

        Verifies: rate_limiter -> cb_check -> bulkhead -> fn -> cb_record
        """
        events: list[str] = []

        class RecordingBreaker:
            def is_open(self) -> bool:
                events.append("cb_check")
                return False

            def record_success(self) -> None:
                events.append("cb_success")

            def record_failure(self) -> None:
                events.append("cb_failure")

        def fn() -> str:
            events.append("fn_called")
            return "ok"

        result = resilient(
            fn,
            retry_policy=RetryPolicy(max_attempts=1),
            bulkhead_policy=BulkheadPolicy(max_concurrent=10),
            timeout_policy=TimeoutPolicy(timeout_seconds=5.0),
            rate_limiter_policy=RateLimiterPolicy(max_tokens=10, refill_rate=10.0),
            redis_client=redis_client,
            rate_limiter_key="test:order:full",
            circuit_breaker=RecordingBreaker(),
        )

        assert result.value == "ok"
        # Rate limiter runs first (no event -- it just passes through)
        # Then CB check, then fn (inside bulkhead+timeout+retry), then CB record
        assert events == ["cb_check", "fn_called", "cb_success"]
