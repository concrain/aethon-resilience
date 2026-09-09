"""Unit tests for frozen policy dataclasses."""

import pytest

from aethon_resilience.policies import (
    BulkheadPolicy,
    FallbackPolicy,
    RateLimiterPolicy,
    RetryPolicy,
    TimeoutPolicy,
)


class TestRetryPolicy:
    def test_defaults(self) -> None:
        p = RetryPolicy()
        assert p.max_attempts == 3
        assert p.wait_seconds == 1.0
        assert p.wait_max_seconds == 60.0
        assert p.exponential_base == 2.0
        assert p.retryable_exceptions == (Exception,)

    def test_frozen(self) -> None:
        p = RetryPolicy()
        with pytest.raises(AttributeError):
            p.max_attempts = 5  # type: ignore[misc]

    def test_custom_values(self) -> None:
        p = RetryPolicy(max_attempts=5, wait_seconds=0.5, retryable_exceptions=(ValueError,))
        assert p.max_attempts == 5
        assert p.wait_seconds == 0.5
        assert p.retryable_exceptions == (ValueError,)


class TestBulkheadPolicy:
    def test_defaults(self) -> None:
        p = BulkheadPolicy()
        assert p.max_concurrent == 10
        assert p.max_wait_seconds == 0.0

    def test_frozen(self) -> None:
        p = BulkheadPolicy()
        with pytest.raises(AttributeError):
            p.max_concurrent = 20  # type: ignore[misc]


class TestRateLimiterPolicy:
    def test_defaults(self) -> None:
        p = RateLimiterPolicy()
        assert p.max_tokens == 100
        assert p.refill_rate == 10.0
        assert p.key_prefix == "resilience:rate_limit"

    def test_frozen(self) -> None:
        p = RateLimiterPolicy()
        with pytest.raises(AttributeError):
            p.max_tokens = 200  # type: ignore[misc]


class TestTimeoutPolicy:
    def test_defaults(self) -> None:
        p = TimeoutPolicy()
        assert p.timeout_seconds == 30.0

    def test_frozen(self) -> None:
        p = TimeoutPolicy()
        with pytest.raises(AttributeError):
            p.timeout_seconds = 60.0  # type: ignore[misc]


class TestFallbackPolicy:
    def test_defaults(self) -> None:
        p = FallbackPolicy()
        assert p.fallback_fn is None
        assert p.fallback_async_fn is None
        assert p.exceptions == (Exception,)

    def test_frozen(self) -> None:
        p = FallbackPolicy()
        with pytest.raises(AttributeError):
            p.fallback_fn = lambda: None  # type: ignore[misc]

    def test_with_callable(self) -> None:
        def my_fallback() -> str:
            return "fallback"

        p = FallbackPolicy(fallback_fn=my_fallback)
        assert p.fallback_fn is my_fallback
