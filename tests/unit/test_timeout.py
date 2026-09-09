"""Unit tests for timeout primitives."""

import asyncio
import time

import pytest

from aethon_resilience.exceptions import TimeoutExceededError
from aethon_resilience.policies import TimeoutPolicy
from aethon_resilience.timeout import timeout_async, timeout_sync


class TestTimeoutSync:
    def test_completes_within_budget(self) -> None:
        result = timeout_sync(lambda: 42, policy=TimeoutPolicy(timeout_seconds=1.0))
        assert result == 42

    def test_exceeds_budget(self) -> None:
        def slow() -> None:
            time.sleep(2.0)

        with pytest.raises(TimeoutExceededError, match="exceeded timeout"):
            timeout_sync(slow, policy=TimeoutPolicy(timeout_seconds=0.05))

    def test_default_policy(self) -> None:
        result = timeout_sync(lambda: "ok")
        assert result == "ok"

    def test_passes_args(self) -> None:
        def add(a: int, b: int) -> int:
            return a + b

        result = timeout_sync(add, 3, b=4, policy=TimeoutPolicy(timeout_seconds=1.0))
        assert result == 7

    def test_propagates_exception(self) -> None:
        def raise_it() -> None:
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            timeout_sync(raise_it, policy=TimeoutPolicy(timeout_seconds=1.0))


class TestTimeoutAsync:
    @pytest.mark.asyncio
    async def test_completes_within_budget(self) -> None:
        async def ok() -> int:
            return 42

        result = await timeout_async(ok, policy=TimeoutPolicy(timeout_seconds=1.0))
        assert result == 42

    @pytest.mark.asyncio
    async def test_exceeds_budget(self) -> None:
        async def slow() -> None:
            await asyncio.sleep(2.0)

        with pytest.raises(TimeoutExceededError, match="exceeded timeout"):
            await timeout_async(slow, policy=TimeoutPolicy(timeout_seconds=0.05))

    @pytest.mark.asyncio
    async def test_passes_args(self) -> None:
        async def add(a: int, b: int) -> int:
            return a + b

        result = await timeout_async(add, 5, b=6, policy=TimeoutPolicy(timeout_seconds=1.0))
        assert result == 11

    @pytest.mark.asyncio
    async def test_propagates_exception(self) -> None:
        async def raise_it() -> None:
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            await timeout_async(raise_it, policy=TimeoutPolicy(timeout_seconds=1.0))
