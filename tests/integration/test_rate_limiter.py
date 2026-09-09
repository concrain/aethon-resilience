"""Integration tests for rate limiter with fakeredis[lua]."""

import pytest
import fakeredis
import fakeredis.aioredis

from aethon_resilience.exceptions import RateLimitExceededError
from aethon_resilience.policies import RateLimiterPolicy
from aethon_resilience.rate_limiter import AsyncRateLimiter, RateLimiter


@pytest.fixture
def redis_client() -> fakeredis.FakeRedis:
    return fakeredis.FakeRedis()


@pytest.fixture
def async_redis_client() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis()


class TestRateLimiterIntegration:
    def test_allows_within_limit(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(max_tokens=5, refill_rate=1.0)
        limiter = RateLimiter(redis_client, policy, key="test:rl:1")
        result = limiter.acquire()
        assert result.allowed is True
        assert result.tokens_remaining == 4

    def test_consumes_tokens(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(max_tokens=3, refill_rate=1.0)
        limiter = RateLimiter(redis_client, policy, key="test:rl:2")

        r1 = limiter.acquire()
        assert r1.allowed is True
        assert r1.tokens_remaining == 2

        r2 = limiter.acquire()
        assert r2.allowed is True
        assert r2.tokens_remaining == 1

        r3 = limiter.acquire()
        assert r3.allowed is True
        assert r3.tokens_remaining == 0

    def test_denies_when_exhausted(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)
        limiter = RateLimiter(redis_client, policy, key="test:rl:3")

        r1 = limiter.acquire()
        assert r1.allowed is True

        r2 = limiter.acquire()
        assert r2.allowed is False
        assert r2.retry_after_seconds > 0

    def test_acquire_or_raise(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)
        limiter = RateLimiter(redis_client, policy, key="test:rl:4")

        limiter.acquire_or_raise()  # First should succeed

        with pytest.raises(RateLimitExceededError, match="Rate limit exceeded"):
            limiter.acquire_or_raise()

    def test_multi_token_consume(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(max_tokens=10, refill_rate=1.0)
        limiter = RateLimiter(redis_client, policy, key="test:rl:5")

        result = limiter.acquire(tokens=5)
        assert result.allowed is True
        assert result.tokens_remaining == 5

        result = limiter.acquire(tokens=6)
        assert result.allowed is False

    def test_ttl_is_set(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(max_tokens=100, refill_rate=10.0)
        limiter = RateLimiter(redis_client, policy, key="test:rl:6")
        limiter.acquire()

        ttl = redis_client.ttl("test:rl:6")
        # TTL = ceil(100 / 10) + 60 = 70
        assert ttl == 70

    def test_separate_keys_independent(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)
        limiter_a = RateLimiter(redis_client, policy, key="test:rl:a")
        limiter_b = RateLimiter(redis_client, policy, key="test:rl:b")

        limiter_a.acquire()
        # b should still have its full bucket
        result = limiter_b.acquire()
        assert result.allowed is True

    def test_default_key_from_policy(self, redis_client: fakeredis.FakeRedis) -> None:
        policy = RateLimiterPolicy(key_prefix="custom:prefix")
        limiter = RateLimiter(redis_client, policy)
        limiter.acquire()
        assert redis_client.exists("custom:prefix")


class TestAsyncRateLimiterIntegration:
    @pytest.mark.asyncio
    async def test_allows_within_limit(
        self, async_redis_client: fakeredis.aioredis.FakeRedis
    ) -> None:
        policy = RateLimiterPolicy(max_tokens=5, refill_rate=1.0)
        limiter = AsyncRateLimiter(async_redis_client, policy, key="test:arl:1")
        result = await limiter.acquire()
        assert result.allowed is True
        assert result.tokens_remaining == 4

    @pytest.mark.asyncio
    async def test_denies_when_exhausted(
        self, async_redis_client: fakeredis.aioredis.FakeRedis
    ) -> None:
        policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)
        limiter = AsyncRateLimiter(async_redis_client, policy, key="test:arl:2")

        r1 = await limiter.acquire()
        assert r1.allowed is True

        r2 = await limiter.acquire()
        assert r2.allowed is False
        assert r2.retry_after_seconds > 0

    @pytest.mark.asyncio
    async def test_acquire_or_raise(
        self, async_redis_client: fakeredis.aioredis.FakeRedis
    ) -> None:
        policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)
        limiter = AsyncRateLimiter(async_redis_client, policy, key="test:arl:3")

        await limiter.acquire_or_raise()

        with pytest.raises(RateLimitExceededError):
            await limiter.acquire_or_raise()
