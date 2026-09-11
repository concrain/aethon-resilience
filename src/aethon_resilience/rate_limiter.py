"""Rate limiter primitives using Redis Lua token bucket.

Provides RateLimiter (sync) and AsyncRateLimiter (async) that use the
token_bucket.lua script for atomic rate limiting in Redis.
"""

from __future__ import annotations

import time
from typing import Any

from .exceptions import RateLimitExceededError
from ._otel import rate_limiter_rejected_counter
from .policies import RateLimiterPolicy
from .results import RateLimitResult
from ._lua import load_script

_TOKEN_BUCKET_LUA: str | None = None


def _get_script() -> str:
    """Lazy-load the Lua script (cached after first call)."""
    global _TOKEN_BUCKET_LUA  # noqa: PLW0603
    if _TOKEN_BUCKET_LUA is None:
        _TOKEN_BUCKET_LUA = load_script("token_bucket")
    return _TOKEN_BUCKET_LUA


class RateLimiter:
    """Synchronous rate limiter backed by Redis token bucket."""

    def __init__(
        self,
        redis_client: Any,
        policy: RateLimiterPolicy | None = None,
        key: str | None = None,
    ) -> None:
        self._redis = redis_client
        self._policy = policy or RateLimiterPolicy()
        self._key = key or self._policy.key_prefix
        self._script = self._redis.register_script(_get_script())

    def acquire(self, tokens: int = 1) -> RateLimitResult:
        """Attempt to acquire *tokens* from the bucket.

        Returns a RateLimitResult. Does NOT raise on denial -- check
        result.allowed. Use acquire_or_raise() for exception-based flow.
        """
        now_ms = int(time.time() * 1000)
        result = self._script(
            keys=[self._key],
            args=[
                self._policy.max_tokens,
                self._policy.refill_rate,
                now_ms,
                tokens,
            ],
        )
        allowed, remaining, retry_after_ms = result
        return RateLimitResult(
            allowed=bool(allowed),
            tokens_remaining=int(remaining),
            retry_after_seconds=retry_after_ms / 1000.0,
        )

    def acquire_or_raise(self, tokens: int = 1) -> RateLimitResult:
        """Acquire tokens or raise RateLimitExceededError."""
        result = self.acquire(tokens)
        if not result.allowed:
            rate_limiter_rejected_counter.add(1)
            raise RateLimitExceededError(
                f"Rate limit exceeded: retry after {result.retry_after_seconds:.2f}s"
            )
        return result


class AsyncRateLimiter:
    """Async rate limiter backed by Redis token bucket."""

    def __init__(
        self,
        redis_client: Any,
        policy: RateLimiterPolicy | None = None,
        key: str | None = None,
    ) -> None:
        self._redis = redis_client
        self._policy = policy or RateLimiterPolicy()
        self._key = key or self._policy.key_prefix
        self._script = self._redis.register_script(_get_script())

    async def acquire(self, tokens: int = 1) -> RateLimitResult:
        """Attempt to acquire *tokens* from the bucket (async)."""
        now_ms = int(time.time() * 1000)
        result = await self._script(
            keys=[self._key],
            args=[
                self._policy.max_tokens,
                self._policy.refill_rate,
                now_ms,
                tokens,
            ],
        )
        allowed, remaining, retry_after_ms = result
        return RateLimitResult(
            allowed=bool(allowed),
            tokens_remaining=int(remaining),
            retry_after_seconds=retry_after_ms / 1000.0,
        )

    async def acquire_or_raise(self, tokens: int = 1) -> RateLimitResult:
        """Acquire tokens or raise RateLimitExceededError (async)."""
        result = await self.acquire(tokens)
        if not result.allowed:
            rate_limiter_rejected_counter.add(1)
            raise RateLimitExceededError(
                f"Rate limit exceeded: retry after {result.retry_after_seconds:.2f}s"
            )
        return result
