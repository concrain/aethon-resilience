"""Retry primitives wrapping tenacity.

Provides retry_sync and retry_async that translate RetryPolicy into
tenacity configuration. Records resilience.retry.attempts counter.
"""

from __future__ import annotations

import time
from typing import Any, Callable, TypeVar

from tenacity import (
    RetryError,
    retry,
    stop_after_attempt,
    wait_exponential,
)

from .exceptions import AllAttemptsFailedError
from ._otel import retry_attempts_counter
from .policies import RetryPolicy
from .results import RetryResult

F = TypeVar("F", bound=Callable[..., Any])


def retry_sync(
    fn: Callable[..., Any],
    *args: Any,
    policy: RetryPolicy | None = None,
    **kwargs: Any,
) -> RetryResult:
    """Execute *fn* with synchronous retry governed by *policy*.

    Returns a RetryResult with value, attempt count, and total wait time.
    Raises AllAttemptsFailedError if all attempts are exhausted.
    """
    policy = policy or RetryPolicy()

    attempts = 0
    t0 = time.monotonic()

    @retry(
        stop=stop_after_attempt(policy.max_attempts),
        wait=wait_exponential(
            multiplier=policy.wait_seconds,
            max=policy.wait_max_seconds,
            exp_base=policy.exponential_base,
        ),
        retry=_retry_if(policy.retryable_exceptions),
        reraise=False,
    )
    def _inner() -> Any:
        nonlocal attempts
        attempts += 1
        return fn(*args, **kwargs)

    try:
        value = _inner()
    except RetryError as exc:
        elapsed = time.monotonic() - t0
        retry_attempts_counter.add(attempts)
        raise AllAttemptsFailedError(
            f"All {attempts} attempts failed"
        ) from exc

    elapsed = time.monotonic() - t0
    retry_attempts_counter.add(attempts)
    return RetryResult(value=value, attempts=attempts, total_wait_seconds=elapsed)


async def retry_async(
    fn: Callable[..., Any],
    *args: Any,
    policy: RetryPolicy | None = None,
    **kwargs: Any,
) -> RetryResult:
    """Execute *fn* (async callable) with retry governed by *policy*.

    Returns a RetryResult with value, attempt count, and total wait time.
    Raises AllAttemptsFailedError if all attempts are exhausted.
    """

    policy = policy or RetryPolicy()

    attempts = 0
    t0 = time.monotonic()

    @retry(
        stop=stop_after_attempt(policy.max_attempts),
        wait=wait_exponential(
            multiplier=policy.wait_seconds,
            max=policy.wait_max_seconds,
            exp_base=policy.exponential_base,
        ),
        retry=_retry_if(policy.retryable_exceptions),
        reraise=False,
    )
    async def _inner() -> Any:
        nonlocal attempts
        attempts += 1
        return await fn(*args, **kwargs)

    try:
        value = await _inner()
    except RetryError as exc:
        elapsed = time.monotonic() - t0
        retry_attempts_counter.add(attempts)
        raise AllAttemptsFailedError(
            f"All {attempts} attempts failed"
        ) from exc

    elapsed = time.monotonic() - t0
    retry_attempts_counter.add(attempts)
    return RetryResult(value=value, attempts=attempts, total_wait_seconds=elapsed)


def _retry_if(
    exceptions: tuple[type[BaseException], ...],
) -> Any:
    """Build a tenacity retry predicate for the given exception types."""
    from tenacity import retry_if_exception_type

    return retry_if_exception_type(exceptions)
