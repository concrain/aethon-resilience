"""Fallback primitives -- execute a fallback function on failure.

Provides with_fallback (sync) and with_fallback_async (async).
"""

from __future__ import annotations

from typing import Any, Callable

from ._otel import fallback_invoked_counter
from .policies import FallbackPolicy


def with_fallback(
    fn: Callable[..., Any],
    *args: Any,
    policy: FallbackPolicy | None = None,
    **kwargs: Any,
) -> Any:
    """Execute *fn*; on failure, invoke the fallback function.

    If no fallback_fn is configured, re-raises the original exception.
    Returns the fallback result (or primary result on success).
    """
    policy = policy or FallbackPolicy()
    try:
        return fn(*args, **kwargs)
    except policy.exceptions:
        if policy.fallback_fn is not None:
            fallback_invoked_counter.add(1)
            return policy.fallback_fn(*args, **kwargs)
        raise


async def with_fallback_async(
    fn: Callable[..., Any],
    *args: Any,
    policy: FallbackPolicy | None = None,
    **kwargs: Any,
) -> Any:
    """Execute *fn* (async); on failure, invoke the async fallback.

    Uses fallback_async_fn if set, otherwise falls back to fallback_fn
    (called synchronously). Re-raises if no fallback is configured.
    """
    policy = policy or FallbackPolicy()
    try:
        return await fn(*args, **kwargs)
    except policy.exceptions:
        if policy.fallback_async_fn is not None:
            fallback_invoked_counter.add(1)
            return await policy.fallback_async_fn(*args, **kwargs)
        if policy.fallback_fn is not None:
            fallback_invoked_counter.add(1)
            return policy.fallback_fn(*args, **kwargs)
        raise
