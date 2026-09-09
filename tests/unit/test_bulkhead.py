"""Unit tests for bulkhead primitives."""

import asyncio
import threading
import time

import pytest

from aethon_resilience.bulkhead import AsyncBulkhead, Bulkhead
from aethon_resilience.exceptions import BulkheadFullError
from aethon_resilience.policies import BulkheadPolicy


class TestBulkhead:
    def test_allows_within_limit(self) -> None:
        policy = BulkheadPolicy(max_concurrent=2)
        with Bulkhead(policy):
            pass  # Should not raise

    def test_concurrent_threads_limited(self) -> None:
        """Shared Bulkhead instance: second thread is rejected (no wait)."""
        policy = BulkheadPolicy(max_concurrent=1, max_wait_seconds=0.0)
        bh = Bulkhead(policy)
        results: list[str] = []
        errors: list[str] = []

        def worker(name: str) -> None:
            try:
                with bh:
                    time.sleep(0.1)
                    results.append(name)
            except BulkheadFullError:
                errors.append(name)

        t1 = threading.Thread(target=worker, args=("t1",))
        t2 = threading.Thread(target=worker, args=("t2",))
        t1.start()
        time.sleep(0.01)  # Give t1 a head start
        t2.start()
        t1.join()
        t2.join()
        assert "t1" in results
        assert "t2" in errors

    def test_releases_on_exception(self) -> None:
        policy = BulkheadPolicy(max_concurrent=1)
        bh = Bulkhead(policy)
        with pytest.raises(ValueError):
            with bh:
                raise ValueError("boom")
        # Should be able to enter again
        with bh:
            pass

    def test_default_policy(self) -> None:
        bh = Bulkhead()
        with bh:
            pass  # Default 10 concurrent


class TestAsyncBulkhead:
    @pytest.mark.asyncio
    async def test_allows_within_limit(self) -> None:
        policy = BulkheadPolicy(max_concurrent=2)
        async with AsyncBulkhead(policy):
            pass

    @pytest.mark.asyncio
    async def test_releases_on_exception(self) -> None:
        policy = BulkheadPolicy(max_concurrent=1)
        bh = AsyncBulkhead(policy)
        with pytest.raises(ValueError):
            async with bh:
                raise ValueError("boom")
        async with bh:
            pass

    @pytest.mark.asyncio
    async def test_with_wait_timeout(self) -> None:
        policy = BulkheadPolicy(max_concurrent=1, max_wait_seconds=0.05)
        bh = AsyncBulkhead(policy)

        async def hold() -> None:
            async with bh:
                await asyncio.sleep(0.2)

        task = asyncio.create_task(hold())
        await asyncio.sleep(0.01)

        with pytest.raises(BulkheadFullError):
            async with bh:
                pass

        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_rejects_no_wait_when_full(self) -> None:
        """No-wait async bulkhead rejects when semaphore is exhausted."""
        policy = BulkheadPolicy(max_concurrent=1, max_wait_seconds=0.0)
        bh = AsyncBulkhead(policy)

        async def hold() -> None:
            async with bh:
                await asyncio.sleep(0.2)

        task = asyncio.create_task(hold())
        await asyncio.sleep(0.01)

        with pytest.raises(BulkheadFullError):
            async with bh:
                pass

        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_default_policy(self) -> None:
        bh = AsyncBulkhead()
        async with bh:
            pass
