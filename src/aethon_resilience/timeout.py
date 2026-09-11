"""Timeout primitives -- sync via concurrent.futures, async via asyncio.timeout.

Raises TimeoutExceededError when the operation exceeds its time budget.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
from typing import Any, Callable

from .exceptions import TimeoutExceededError
from ._otel import timeout_exceeded_counter
from .policies import TimeoutPolicy


def timeout_sync(
    fn: Callable[..., Any],
    *args: Any,
    policy: TimeoutPolicy | None = None,
    **kwargs: Any,
) -> Any:
    """Execute *fn* with a synchronous timeout.

    Uses concurrent.futures.ThreadPoolExecutor to enforce the deadline.
    Raises TimeoutExceededError if the operation exceeds the budget.
    """
    policy = policy or TimeoutPolicy()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(fn, *args, **kwargs)
        try:
            return future.result(timeout=policy.timeout_seconds)
        except concurrent.futures.TimeoutError:
            future.cancel()
            timeout_exceeded_counter.add(1)
            raise TimeoutExceededError(
                f"Operation exceeded timeout of {policy.timeout_seconds}s"
            )


async def timeout_async(
    fn: Callable[..., Any],
    *args: Any,
    policy: TimeoutPolicy | None = None,
    **kwargs: Any,
) -> Any:
    """Execute *fn* (async callable) with an async timeout.

    Uses asyncio.timeout (Python 3.11+) to enforce the deadline.
    Raises TimeoutExceededError if the operation exceeds the budget.
    """
    policy = policy or TimeoutPolicy()
    try:
        async with asyncio.timeout(policy.timeout_seconds):
            return await fn(*args, **kwargs)
    except asyncio.TimeoutError:
        timeout_exceeded_counter.add(1)
        raise TimeoutExceededError(
            f"Operation exceeded timeout of {policy.timeout_seconds}s"
        )
