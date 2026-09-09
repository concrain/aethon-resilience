"""Unit tests for frozen result dataclasses."""

import pytest

from aethon_resilience.results import RateLimitResult, ResilientResult, RetryResult


class TestRetryResult:
    def test_fields(self) -> None:
        r = RetryResult(value="ok", attempts=2, total_wait_seconds=1.5)
        assert r.value == "ok"
        assert r.attempts == 2
        assert r.total_wait_seconds == 1.5

    def test_frozen(self) -> None:
        r = RetryResult(value="ok", attempts=1, total_wait_seconds=0.0)
        with pytest.raises(AttributeError):
            r.value = "changed"  # type: ignore[misc]


class TestRateLimitResult:
    def test_allowed(self) -> None:
        r = RateLimitResult(allowed=True, tokens_remaining=99, retry_after_seconds=0.0)
        assert r.allowed is True
        assert r.tokens_remaining == 99
        assert r.retry_after_seconds == 0.0

    def test_denied(self) -> None:
        r = RateLimitResult(allowed=False, tokens_remaining=0, retry_after_seconds=5.0)
        assert r.allowed is False
        assert r.retry_after_seconds == 5.0

    def test_frozen(self) -> None:
        r = RateLimitResult(allowed=True, tokens_remaining=50, retry_after_seconds=0.0)
        with pytest.raises(AttributeError):
            r.allowed = False  # type: ignore[misc]


class TestResilientResult:
    def test_fields(self) -> None:
        r = ResilientResult(value=42, attempts=3, duration_ms=150.5, fallback_used=False)
        assert r.value == 42
        assert r.attempts == 3
        assert r.duration_ms == 150.5
        assert r.fallback_used is False

    def test_frozen(self) -> None:
        r = ResilientResult(value=42, attempts=1, duration_ms=10.0, fallback_used=True)
        with pytest.raises(AttributeError):
            r.fallback_used = False  # type: ignore[misc]
