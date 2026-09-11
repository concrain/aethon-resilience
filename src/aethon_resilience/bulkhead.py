"""Bulkhead primitives -- concurrency limiters via semaphores.

Provides Bulkhead (sync) and AsyncBulkhead (async) context managers
that cap concurrent executions. Raises BulkheadFullError when capacity
is exhausted.
"""

from __future__ import annotations

import asyncio
import threading
from types import TracebackType

from .exceptions import BulkheadFullError
from ._otel import bulkhead_rejected_counter
from .policies import BulkheadPolicy


class Bulkhead:
    """Synchronous concurrency limiter using threading.Semaphore."""

    def __init__(self, policy: BulkheadPolicy | None = None) -> None:
        self._policy = policy or BulkheadPolicy()
        self._semaphore = threading.Semaphore(self._policy.max_concurrent)

    def __enter__(self) -> Bulkhead:
        acquired = self._semaphore.acquire(
            blocking=self._policy.max_wait_seconds > 0,
            timeout=self._policy.max_wait_seconds if self._policy.max_wait_seconds > 0 else None,
        )
        if not acquired:
            bulkhead_rejected_counter.add(1)
            raise BulkheadFullError(
                f"Bulkhead full: {self._policy.max_concurrent} concurrent slots exhausted"
            )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self._semaphore.release()


class AsyncBulkhead:
    """Async concurrency limiter using asyncio.Semaphore."""

    def __init__(self, policy: BulkheadPolicy | None = None) -> None:
        self._policy = policy or BulkheadPolicy()
        self._semaphore = asyncio.Semaphore(self._policy.max_concurrent)

    async def __aenter__(self) -> AsyncBulkhead:
        if self._policy.max_wait_seconds > 0:
            try:
                await asyncio.wait_for(
                    self._semaphore.acquire(),
                    timeout=self._policy.max_wait_seconds,
                )
            except asyncio.TimeoutError:
                bulkhead_rejected_counter.add(1)
                raise BulkheadFullError(
                    f"Bulkhead full: {self._policy.max_concurrent} concurrent slots exhausted"
                )
        else:
            # Non-blocking check: if no capacity, reject immediately
            if self._semaphore._value <= 0:  # noqa: SLF001
                bulkhead_rejected_counter.add(1)
                raise BulkheadFullError(
                    f"Bulkhead full: {self._policy.max_concurrent} concurrent slots exhausted"
                )
            await self._semaphore.acquire()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self._semaphore.release()
