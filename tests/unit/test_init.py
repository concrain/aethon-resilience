"""Unit tests for package __init__ re-exports."""

import aethon_resilience


class TestPackageInit:
    def test_version(self) -> None:
        assert aethon_resilience.__version__ == "0.1.0"

    def test_all_exports_importable(self) -> None:
        for name in aethon_resilience.__all__:
            assert hasattr(aethon_resilience, name), f"{name} not found in package"

    def test_exception_reexports(self) -> None:
        assert aethon_resilience.ResilienceError is not None
        assert aethon_resilience.BulkheadFullError is not None
        assert aethon_resilience.RateLimitExceededError is not None
        assert aethon_resilience.TimeoutExceededError is not None
        assert aethon_resilience.AllAttemptsFailedError is not None

    def test_policy_reexports(self) -> None:
        assert aethon_resilience.RetryPolicy is not None
        assert aethon_resilience.BulkheadPolicy is not None
        assert aethon_resilience.RateLimiterPolicy is not None
        assert aethon_resilience.TimeoutPolicy is not None
        assert aethon_resilience.FallbackPolicy is not None

    def test_result_reexports(self) -> None:
        assert aethon_resilience.RetryResult is not None
        assert aethon_resilience.RateLimitResult is not None
        assert aethon_resilience.ResilientResult is not None

    def test_protocol_reexport(self) -> None:
        assert aethon_resilience.CircuitBreakerProtocol is not None
