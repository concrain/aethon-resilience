"""Integration test for full compositor with rate limiter (fakeredis)."""

import pytest
import fakeredis

from aethon_resilience.exceptions import RateLimitExceededError
from aethon_resilience.policies import (
    RateLimiterPolicy,
    RetryPolicy,
    TimeoutPolicy,
)
from aethon_resilience.resilient import resilient


@pytest.fixture
def redis_client() -> fakeredis.FakeRedis:
    return fakeredis.FakeRedis()


class TestCompositorWithRateLimiter:
    def test_full_stack_with_rate_limiter(self, redis_client: fakeredis.FakeRedis) -> None:
        result = resilient(
            lambda: "ok",
            retry_policy=RetryPolicy(max_attempts=1),
            timeout_policy=TimeoutPolicy(timeout_seconds=5.0),
            rate_limiter_policy=RateLimiterPolicy(max_tokens=10, refill_rate=10.0),
            redis_client=redis_client,
            rate_limiter_key="test:comp:1",
        )
        assert result.value == "ok"
        assert result.attempts == 1
        assert result.fallback_used is False

    def test_rate_limiter_rejects_before_retry(
        self, redis_client: fakeredis.FakeRedis
    ) -> None:
        policy = RateLimiterPolicy(max_tokens=1, refill_rate=0.001)

        # First call succeeds
        r1 = resilient(
            lambda: "ok",
            rate_limiter_policy=policy,
            redis_client=redis_client,
            rate_limiter_key="test:comp:2",
        )
        assert r1.value == "ok"

        # Second call should fail at rate limiter (before retry even starts)
        with pytest.raises(RateLimitExceededError):
            resilient(
                lambda: "ok",
                rate_limiter_policy=policy,
                redis_client=redis_client,
                rate_limiter_key="test:comp:2",
            )

    def test_compositor_without_rate_limiter(self) -> None:
        """Compositor works without redis/rate limiter."""
        result = resilient(
            lambda: 42,
            retry_policy=RetryPolicy(max_attempts=1),
            timeout_policy=TimeoutPolicy(timeout_seconds=5.0),
        )
        assert result.value == 42
