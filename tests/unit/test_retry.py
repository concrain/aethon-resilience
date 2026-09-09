"""Unit tests for retry primitives."""

import pytest

from aethon_resilience.exceptions import AllAttemptsFailedError
from aethon_resilience.policies import RetryPolicy
from aethon_resilience.retry import retry_async, retry_sync


class TestRetrySyncDefaults:
    def test_success_first_attempt(self) -> None:
        result = retry_sync(lambda: 42)
        assert result.value == 42
        assert result.attempts == 1

    def test_success_after_failures(self) -> None:
        call_count = 0

        def flaky() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("not yet")
            return "ok"

        policy = RetryPolicy(max_attempts=3, wait_seconds=0.01, wait_max_seconds=0.1)
        result = retry_sync(flaky, policy=policy)
        assert result.value == "ok"
        assert result.attempts == 3

    def test_all_attempts_exhausted(self) -> None:
        def always_fail() -> None:
            raise ValueError("boom")

        policy = RetryPolicy(max_attempts=2, wait_seconds=0.01, wait_max_seconds=0.1)
        with pytest.raises(AllAttemptsFailedError):
            retry_sync(always_fail, policy=policy)

    def test_non_retryable_exception_propagates(self) -> None:
        """Non-retryable exceptions propagate immediately without retry."""
        call_count = 0

        def raise_type_error() -> None:
            nonlocal call_count
            call_count += 1
            raise TypeError("wrong type")

        policy = RetryPolicy(
            max_attempts=3,
            wait_seconds=0.01,
            retryable_exceptions=(ValueError,),
        )
        with pytest.raises(TypeError, match="wrong type"):
            retry_sync(raise_type_error, policy=policy)
        assert call_count == 1

    def test_result_has_total_wait(self) -> None:
        result = retry_sync(lambda: 1, policy=RetryPolicy(max_attempts=1))
        assert result.total_wait_seconds >= 0

    def test_passes_args_and_kwargs(self) -> None:
        def add(a: int, b: int) -> int:
            return a + b

        result = retry_sync(add, 3, b=4)
        assert result.value == 7


class TestRetryAsync:
    @pytest.mark.asyncio
    async def test_success_first_attempt(self) -> None:
        async def ok() -> int:
            return 42

        result = await retry_async(ok)
        assert result.value == 42
        assert result.attempts == 1

    @pytest.mark.asyncio
    async def test_success_after_failures(self) -> None:
        call_count = 0

        async def flaky() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("not yet")
            return "ok"

        policy = RetryPolicy(max_attempts=3, wait_seconds=0.01, wait_max_seconds=0.1)
        result = await retry_async(flaky, policy=policy)
        assert result.value == "ok"
        assert result.attempts == 2

    @pytest.mark.asyncio
    async def test_all_attempts_exhausted(self) -> None:
        async def always_fail() -> None:
            raise ValueError("boom")

        policy = RetryPolicy(max_attempts=2, wait_seconds=0.01, wait_max_seconds=0.1)
        with pytest.raises(AllAttemptsFailedError):
            await retry_async(always_fail, policy=policy)

    @pytest.mark.asyncio
    async def test_passes_args(self) -> None:
        async def add(a: int, b: int) -> int:
            return a + b

        result = await retry_async(add, 5, b=6)
        assert result.value == 11
