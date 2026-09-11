"""Resilient compositor -- canonical ordering of all primitives.

The compositor applies primitives in a fixed order:
  1. Rate limiter (if policy provided + redis client)
  2. Circuit breaker check (if breaker provided)
  3. Bulkhead acquire
  4. Timeout enforcement
  5. Retry with exponential backoff
  6. Fallback on final failure
  7. Circuit breaker record (success/failure)

This ordering ensures:
- Rate limiting happens before any work is attempted
- Circuit breaker prevents calls to known-bad dependencies
- Bulkhead limits concurrency of actual work
- Timeout bounds each individual attempt
- Retry wraps the timeout-bounded attempt
- Fallback catches exhausted retries
"""

from __future__ import annotations

import time
from typing import Any, Callable

from .bulkhead import AsyncBulkhead, Bulkhead
from .exceptions import ResilienceError
from ._otel import call_duration_histogram
from .fallback import with_fallback, with_fallback_async
from .policies import (
    BulkheadPolicy,
    FallbackPolicy,
    RateLimiterPolicy,
    RetryPolicy,
    TimeoutPolicy,
)
from .rate_limiter import AsyncRateLimiter, RateLimiter
from .results import ResilientResult
from .retry import retry_async, retry_sync
from .timeout import timeout_async, timeout_sync
from ._protocols import CircuitBreakerProtocol


def resilient(
    fn: Callable[..., Any],
    *args: Any,
    retry_policy: RetryPolicy | None = None,
    bulkhead_policy: BulkheadPolicy | None = None,
    timeout_policy: TimeoutPolicy | None = None,
    fallback_policy: FallbackPolicy | None = None,
    rate_limiter_policy: RateLimiterPolicy | None = None,
    redis_client: Any = None,
    rate_limiter_key: str | None = None,
    circuit_breaker: CircuitBreakerProtocol | None = None,
    **kwargs: Any,
) -> ResilientResult:
    """Execute *fn* through the full resilience stack (sync).

    Returns a ResilientResult with value, attempts, duration, and fallback flag.
    """
    t0 = time.monotonic()
    fallback_used = False
    attempts = 0

    # 1. Rate limiter
    if rate_limiter_policy and redis_client:
        limiter = RateLimiter(redis_client, rate_limiter_policy, key=rate_limiter_key)
        limiter.acquire_or_raise()

    # 2. Circuit breaker check
    if circuit_breaker and circuit_breaker.is_open():
        from .exceptions import ResilienceError

        raise ResilienceError("Circuit breaker is open")

    # Build the inner call chain: timeout -> fn
    def _timed_fn(*a: Any, **kw: Any) -> Any:
        if timeout_policy:
            return timeout_sync(fn, *a, policy=timeout_policy, **kw)
        return fn(*a, **kw)

    # 3. Bulkhead + 4. Timeout + 5. Retry
    def _guarded() -> Any:
        nonlocal attempts

        def _retryable(*a: Any, **kw: Any) -> Any:
            return _timed_fn(*a, **kw)

        if bulkhead_policy:
            with Bulkhead(bulkhead_policy):
                result = retry_sync(_retryable, *args, policy=retry_policy, **kwargs)
        else:
            result = retry_sync(_retryable, *args, policy=retry_policy, **kwargs)

        attempts = result.attempts
        return result.value

    # 6. Fallback wraps the entire guarded call
    try:
        if fallback_policy and fallback_policy.fallback_fn:
            # Wrap _guarded in a callable that matches fallback expectations
            def _guarded_no_args(*_a: Any, **_kw: Any) -> Any:
                return _guarded()

            # Track fallback invocation directly via wrapper
            def _tracked_fallback(*_a: Any, **_kw: Any) -> Any:
                nonlocal fallback_used
                fallback_used = True
                return fallback_policy.fallback_fn(*_a, **_kw)  # type: ignore[misc]

            value = with_fallback(
                _guarded_no_args,
                policy=FallbackPolicy(
                    fallback_fn=_tracked_fallback,
                    exceptions=fallback_policy.exceptions,
                ),
            )
        else:
            value = _guarded()
    except Exception:
        # 7. Circuit breaker record failure
        if circuit_breaker:
            circuit_breaker.record_failure()
        duration_ms = (time.monotonic() - t0) * 1000
        call_duration_histogram.record(duration_ms)
        raise

    # 7. Circuit breaker record success
    if circuit_breaker:
        circuit_breaker.record_success()

    duration_ms = (time.monotonic() - t0) * 1000
    call_duration_histogram.record(duration_ms)
    return ResilientResult(
        value=value,
        attempts=attempts,
        duration_ms=duration_ms,
        fallback_used=fallback_used,
    )


async def resilient_async(
    fn: Callable[..., Any],
    *args: Any,
    retry_policy: RetryPolicy | None = None,
    bulkhead_policy: BulkheadPolicy | None = None,
    timeout_policy: TimeoutPolicy | None = None,
    fallback_policy: FallbackPolicy | None = None,
    rate_limiter_policy: RateLimiterPolicy | None = None,
    redis_client: Any = None,
    rate_limiter_key: str | None = None,
    circuit_breaker: CircuitBreakerProtocol | None = None,
    **kwargs: Any,
) -> ResilientResult:
    """Execute *fn* through the full resilience stack (async).

    Returns a ResilientResult with value, attempts, duration, and fallback flag.
    """
    t0 = time.monotonic()
    fallback_used = False
    attempts = 0

    # 1. Rate limiter
    if rate_limiter_policy and redis_client:
        limiter = AsyncRateLimiter(redis_client, rate_limiter_policy, key=rate_limiter_key)
        await limiter.acquire_or_raise()

    # 2. Circuit breaker check
    if circuit_breaker and circuit_breaker.is_open():
        raise ResilienceError("Circuit breaker is open")

    # Build the inner call chain: timeout -> fn
    async def _timed_fn(*a: Any, **kw: Any) -> Any:
        if timeout_policy:
            return await timeout_async(fn, *a, policy=timeout_policy, **kw)
        return await fn(*a, **kw)

    # 3. Bulkhead + 4. Timeout + 5. Retry
    async def _guarded() -> Any:
        nonlocal attempts

        async def _retryable(*a: Any, **kw: Any) -> Any:
            return await _timed_fn(*a, **kw)

        if bulkhead_policy:
            async with AsyncBulkhead(bulkhead_policy):
                result = await retry_async(_retryable, *args, policy=retry_policy, **kwargs)
        else:
            result = await retry_async(_retryable, *args, policy=retry_policy, **kwargs)

        attempts = result.attempts
        return result.value

    # 6. Fallback wraps the entire guarded call
    try:
        if fallback_policy and (fallback_policy.fallback_async_fn or fallback_policy.fallback_fn):
            async def _guarded_no_args(*_a: Any, **_kw: Any) -> Any:
                return await _guarded()

            # Track fallback invocation directly via wrappers
            tracked_sync_fb = None
            tracked_async_fb = None

            if fallback_policy.fallback_fn:
                def _tracked_fallback(*_a: Any, **_kw: Any) -> Any:
                    nonlocal fallback_used
                    fallback_used = True
                    return fallback_policy.fallback_fn(*_a, **_kw)  # type: ignore[misc]
                tracked_sync_fb = _tracked_fallback

            if fallback_policy.fallback_async_fn:
                async def _tracked_fallback_async(*_a: Any, **_kw: Any) -> Any:
                    nonlocal fallback_used
                    fallback_used = True
                    return await fallback_policy.fallback_async_fn(*_a, **_kw)  # type: ignore[misc]
                tracked_async_fb = _tracked_fallback_async

            value = await with_fallback_async(
                _guarded_no_args,
                policy=FallbackPolicy(
                    fallback_fn=tracked_sync_fb,
                    fallback_async_fn=tracked_async_fb,
                    exceptions=fallback_policy.exceptions,
                ),
            )
        else:
            value = await _guarded()
    except Exception:
        # 7. Circuit breaker record failure
        if circuit_breaker:
            circuit_breaker.record_failure()
        duration_ms = (time.monotonic() - t0) * 1000
        call_duration_histogram.record(duration_ms)
        raise

    # 7. Circuit breaker record success
    if circuit_breaker:
        circuit_breaker.record_success()

    duration_ms = (time.monotonic() - t0) * 1000
    call_duration_histogram.record(duration_ms)
    return ResilientResult(
        value=value,
        attempts=attempts,
        duration_ms=duration_ms,
        fallback_used=fallback_used,
    )
