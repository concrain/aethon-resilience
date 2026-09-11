"""Unit tests for resilient compositor (mocked dependencies)."""

import pytest

from aethon_resilience.exceptions import AllAttemptsFailedError, ResilienceError
from aethon_resilience.policies import (
    BulkheadPolicy,
    FallbackPolicy,
    RetryPolicy,
    TimeoutPolicy,
)
from aethon_resilience.resilient import resilient, resilient_async


class TestResilient:
    def test_simple_call(self) -> None:
        result = resilient(lambda: 42)
        assert result.value == 42
        assert result.attempts == 1
        assert result.fallback_used is False
        assert result.duration_ms >= 0

    def test_with_retry(self) -> None:
        call_count = 0

        def flaky() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("not yet")
            return "ok"

        result = resilient(
            flaky,
            retry_policy=RetryPolicy(max_attempts=3, wait_seconds=0.01, wait_max_seconds=0.1),
        )
        assert result.value == "ok"
        assert result.attempts == 2

    def test_with_timeout(self) -> None:
        result = resilient(
            lambda: "fast",
            timeout_policy=TimeoutPolicy(timeout_seconds=1.0),
        )
        assert result.value == "fast"

    def test_with_bulkhead(self) -> None:
        result = resilient(
            lambda: "ok",
            bulkhead_policy=BulkheadPolicy(max_concurrent=5),
        )
        assert result.value == "ok"

    def test_with_fallback(self) -> None:
        def fail() -> None:
            raise ValueError("boom")

        result = resilient(
            fail,
            retry_policy=RetryPolicy(max_attempts=1, wait_seconds=0.01),
            fallback_policy=FallbackPolicy(
                fallback_fn=lambda: "fallback",
                exceptions=(AllAttemptsFailedError,),
            ),
        )
        assert result.value == "fallback"
        assert result.fallback_used is True

    def test_fallback_used_after_multi_attempt_retry_exhaustion(self) -> None:
        """GAP-08: fallback_used must be True even when retry ran multiple attempts."""
        call_count = 0

        def always_fail() -> None:
            nonlocal call_count
            call_count += 1
            raise ValueError("boom")

        result = resilient(
            always_fail,
            retry_policy=RetryPolicy(max_attempts=3, wait_seconds=0.01, wait_max_seconds=0.1),
            fallback_policy=FallbackPolicy(
                fallback_fn=lambda: "default",
                exceptions=(AllAttemptsFailedError,),
            ),
        )
        assert result.value == "default"
        assert result.fallback_used is True
        assert call_count == 3  # all 3 attempts were made

    def test_circuit_breaker_open(self) -> None:
        class FakeBreaker:
            def is_open(self) -> bool:
                return True

            def record_success(self) -> None:
                pass

            def record_failure(self) -> None:
                pass

        with pytest.raises(ResilienceError, match="Circuit breaker is open"):
            resilient(lambda: 42, circuit_breaker=FakeBreaker())

    def test_circuit_breaker_records_success(self) -> None:
        recorded: list[str] = []

        class FakeBreaker:
            def is_open(self) -> bool:
                return False

            def record_success(self) -> None:
                recorded.append("success")

            def record_failure(self) -> None:
                recorded.append("failure")

        resilient(lambda: 42, circuit_breaker=FakeBreaker())
        assert recorded == ["success"]

    def test_circuit_breaker_records_failure(self) -> None:
        recorded: list[str] = []

        class FakeBreaker:
            def is_open(self) -> bool:
                return False

            def record_success(self) -> None:
                recorded.append("success")

            def record_failure(self) -> None:
                recorded.append("failure")

        def always_fail() -> None:
            raise ValueError("boom")

        with pytest.raises(AllAttemptsFailedError):
            resilient(
                always_fail,
                retry_policy=RetryPolicy(max_attempts=1, wait_seconds=0.01),
                circuit_breaker=FakeBreaker(),
            )
        assert recorded == ["failure"]


class TestResilientAsync:
    @pytest.mark.asyncio
    async def test_simple_call(self) -> None:
        async def ok() -> int:
            return 42

        result = await resilient_async(ok)
        assert result.value == 42
        assert result.attempts == 1

    @pytest.mark.asyncio
    async def test_with_retry(self) -> None:
        call_count = 0

        async def flaky() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("not yet")
            return "ok"

        result = await resilient_async(
            flaky,
            retry_policy=RetryPolicy(max_attempts=3, wait_seconds=0.01, wait_max_seconds=0.1),
        )
        assert result.value == "ok"
        assert result.attempts == 2

    @pytest.mark.asyncio
    async def test_with_fallback(self) -> None:
        async def fail() -> None:
            raise ValueError("boom")

        async def fb() -> str:
            return "async_fallback"

        result = await resilient_async(
            fail,
            retry_policy=RetryPolicy(max_attempts=1, wait_seconds=0.01),
            fallback_policy=FallbackPolicy(
                fallback_async_fn=fb,
                exceptions=(AllAttemptsFailedError,),
            ),
        )
        assert result.value == "async_fallback"
        assert result.fallback_used is True

    @pytest.mark.asyncio
    async def test_fallback_used_after_multi_attempt_retry_exhaustion(self) -> None:
        """GAP-08: fallback_used must be True even when retry ran multiple attempts."""
        call_count = 0

        async def always_fail() -> None:
            nonlocal call_count
            call_count += 1
            raise ValueError("boom")

        async def fb() -> str:
            return "async_default"

        result = await resilient_async(
            always_fail,
            retry_policy=RetryPolicy(max_attempts=3, wait_seconds=0.01, wait_max_seconds=0.1),
            fallback_policy=FallbackPolicy(
                fallback_async_fn=fb,
                exceptions=(AllAttemptsFailedError,),
            ),
        )
        assert result.value == "async_default"
        assert result.fallback_used is True
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_with_bulkhead(self) -> None:
        async def ok() -> str:
            return "ok"

        result = await resilient_async(
            ok,
            bulkhead_policy=BulkheadPolicy(max_concurrent=5),
        )
        assert result.value == "ok"

    @pytest.mark.asyncio
    async def test_with_timeout(self) -> None:
        async def ok() -> str:
            return "fast"

        result = await resilient_async(
            ok,
            timeout_policy=TimeoutPolicy(timeout_seconds=1.0),
        )
        assert result.value == "fast"

    @pytest.mark.asyncio
    async def test_circuit_breaker_open(self) -> None:
        class FakeBreaker:
            def is_open(self) -> bool:
                return True

            def record_success(self) -> None:
                pass

            def record_failure(self) -> None:
                pass

        async def ok() -> int:
            return 42

        with pytest.raises(ResilienceError, match="Circuit breaker is open"):
            await resilient_async(ok, circuit_breaker=FakeBreaker())

    @pytest.mark.asyncio
    async def test_circuit_breaker_records_success(self) -> None:
        recorded: list[str] = []

        class FakeBreaker:
            def is_open(self) -> bool:
                return False

            def record_success(self) -> None:
                recorded.append("success")

            def record_failure(self) -> None:
                recorded.append("failure")

        async def ok() -> int:
            return 42

        await resilient_async(ok, circuit_breaker=FakeBreaker())
        assert recorded == ["success"]

    @pytest.mark.asyncio
    async def test_circuit_breaker_records_failure(self) -> None:
        recorded: list[str] = []

        class FakeBreaker:
            def is_open(self) -> bool:
                return False

            def record_success(self) -> None:
                recorded.append("success")

            def record_failure(self) -> None:
                recorded.append("failure")

        async def always_fail() -> None:
            raise ValueError("boom")

        with pytest.raises(AllAttemptsFailedError):
            await resilient_async(
                always_fail,
                retry_policy=RetryPolicy(max_attempts=1, wait_seconds=0.01),
                circuit_breaker=FakeBreaker(),
            )
        assert recorded == ["failure"]

    @pytest.mark.asyncio
    async def test_with_rate_limiter(self) -> None:
        """Cover async rate limiter path (lines 165-166)."""
        from unittest.mock import AsyncMock, MagicMock
        from aethon_resilience.policies import RateLimiterPolicy

        mock_redis = MagicMock()
        mock_script = AsyncMock(return_value=[1, 9, 0])  # allowed
        mock_redis.register_script.return_value = mock_script

        async def ok() -> int:
            return 42

        result = await resilient_async(
            ok,
            rate_limiter_policy=RateLimiterPolicy(),
            redis_client=mock_redis,
            rate_limiter_key="test-key",
        )
        assert result.value == 42

    @pytest.mark.asyncio
    async def test_with_sync_fallback(self) -> None:
        """Cover sync fallback wrapper in async path (lines 205-209)."""
        async def fail() -> None:
            raise ValueError("boom")

        result = await resilient_async(
            fail,
            retry_policy=RetryPolicy(max_attempts=1, wait_seconds=0.01),
            fallback_policy=FallbackPolicy(
                fallback_fn=lambda: "sync_fb",
                exceptions=(AllAttemptsFailedError,),
            ),
        )
        assert result.value == "sync_fb"
        assert result.fallback_used is True
