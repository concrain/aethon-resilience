"""Frozen policy dataclasses for resilience primitives.

Each policy is immutable (frozen=True) and carries the configuration
for exactly one primitive. Policies are pure data -- no behavior.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Configuration for retry behavior."""

    max_attempts: int = 3
    wait_seconds: float = 1.0
    wait_max_seconds: float = 60.0
    exponential_base: float = 2.0
    retryable_exceptions: tuple[type[BaseException], ...] = (Exception,)


@dataclass(frozen=True, slots=True)
class BulkheadPolicy:
    """Configuration for bulkhead (concurrency limiter)."""

    max_concurrent: int = 10
    max_wait_seconds: float = 0.0


@dataclass(frozen=True, slots=True)
class RateLimiterPolicy:
    """Configuration for token-bucket rate limiter."""

    max_tokens: int = 100
    refill_rate: float = 10.0
    key_prefix: str = "resilience:rate_limit"


@dataclass(frozen=True, slots=True)
class TimeoutPolicy:
    """Configuration for timeout enforcement."""

    timeout_seconds: float = 30.0


@dataclass(frozen=True, slots=True)
class FallbackPolicy:
    """Configuration for fallback behavior."""

    fallback_fn: Callable[..., Any] | None = None
    fallback_async_fn: Callable[..., Any] | None = None
    exceptions: tuple[type[BaseException], ...] = (Exception,)
