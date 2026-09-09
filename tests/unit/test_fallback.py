"""Unit tests for fallback primitives."""

import pytest

from aethon_resilience.fallback import with_fallback, with_fallback_async
from aethon_resilience.policies import FallbackPolicy


class TestWithFallback:
    def test_returns_primary_on_success(self) -> None:
        result = with_fallback(lambda: 42, policy=FallbackPolicy(fallback_fn=lambda: 0))
        assert result == 42

    def test_returns_fallback_on_failure(self) -> None:
        def fail() -> None:
            raise ValueError("boom")

        policy = FallbackPolicy(fallback_fn=lambda: "fallback", exceptions=(ValueError,))
        result = with_fallback(fail, policy=policy)
        assert result == "fallback"

    def test_reraises_without_fallback(self) -> None:
        def fail() -> None:
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            with_fallback(fail, policy=FallbackPolicy())

    def test_reraises_non_matching_exception(self) -> None:
        def fail() -> None:
            raise TypeError("wrong")

        policy = FallbackPolicy(fallback_fn=lambda: "fallback", exceptions=(ValueError,))
        with pytest.raises(TypeError, match="wrong"):
            with_fallback(fail, policy=policy)

    def test_passes_args_to_primary(self) -> None:
        def add(a: int, b: int) -> int:
            return a + b

        result = with_fallback(add, 3, b=4)
        assert result == 7

    def test_passes_args_to_fallback(self) -> None:
        def fail(a: int) -> None:
            raise ValueError("boom")

        def fallback(a: int) -> int:
            return a * 10

        policy = FallbackPolicy(fallback_fn=fallback, exceptions=(ValueError,))
        result = with_fallback(fail, 5, policy=policy)
        assert result == 50


class TestWithFallbackAsync:
    @pytest.mark.asyncio
    async def test_returns_primary_on_success(self) -> None:
        async def ok() -> int:
            return 42

        async def fb() -> int:
            return 0

        result = await with_fallback_async(ok, policy=FallbackPolicy(fallback_async_fn=fb))
        assert result == 42

    @pytest.mark.asyncio
    async def test_returns_async_fallback_on_failure(self) -> None:
        async def fail() -> None:
            raise ValueError("boom")

        async def fb() -> str:
            return "async_fallback"

        policy = FallbackPolicy(fallback_async_fn=fb, exceptions=(ValueError,))
        result = await with_fallback_async(fail, policy=policy)
        assert result == "async_fallback"

    @pytest.mark.asyncio
    async def test_falls_back_to_sync_fn(self) -> None:
        async def fail() -> None:
            raise ValueError("boom")

        policy = FallbackPolicy(fallback_fn=lambda: "sync_fallback", exceptions=(ValueError,))
        result = await with_fallback_async(fail, policy=policy)
        assert result == "sync_fallback"

    @pytest.mark.asyncio
    async def test_reraises_without_fallback(self) -> None:
        async def fail() -> None:
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            await with_fallback_async(fail, policy=FallbackPolicy())
