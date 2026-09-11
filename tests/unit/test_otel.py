"""Unit tests for OTel instrumentation hooks.

Verifies that each resilience primitive emits the correct OTel metric
when triggered, using mock counters/histograms patched into _otel module.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from aethon_resilience._otel import HAS_OTEL


class TestOtelNoOpFallback:
    """Verify no-op fallback when OTel is not installed."""

    def test_has_otel_reflects_availability(self) -> None:
        # In test env OTel is not installed, so HAS_OTEL should be False
        assert HAS_OTEL is False

    def test_noop_counter_add_does_nothing(self) -> None:
        from aethon_resilience._otel import retry_attempts_counter

        # Should not raise
        retry_attempts_counter.add(1)
        retry_attempts_counter.add(5, {"key": "value"})

    def test_noop_histogram_record_does_nothing(self) -> None:
        from aethon_resilience._otel import call_duration_histogram

        # Should not raise
        call_duration_histogram.record(42.5)
        call_duration_histogram.record(100.0, {"key": "value"})


class TestRetryOtelEmission:
    """Verify resilience.retry.attempts counter is emitted."""

    def test_retry_sync_emits_counter_on_success(self) -> None:
        mock_counter = MagicMock()
        with patch("aethon_resilience.retry.retry_attempts_counter", mock_counter):
            from aethon_resilience.retry import retry_sync

            result = retry_sync(lambda: 42)
            assert result.value == 42
            mock_counter.add.assert_called_once_with(1)

    def test_retry_sync_emits_counter_on_failure(self) -> None:
        from aethon_resilience.exceptions import AllAttemptsFailedError
        from aethon_resilience.policies import RetryPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.retry.retry_attempts_counter", mock_counter):
            from aethon_resilience.retry import retry_sync

            with pytest.raises(AllAttemptsFailedError):
                retry_sync(
                    lambda: (_ for _ in ()).throw(ValueError("boom")),
                    policy=RetryPolicy(max_attempts=2, wait_seconds=0.01, wait_max_seconds=0.1),
                )
            mock_counter.add.assert_called_once_with(2)

    def test_retry_sync_emits_correct_attempt_count(self) -> None:
        call_count = 0

        def flaky() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("not yet")
            return "ok"

        mock_counter = MagicMock()
        with patch("aethon_resilience.retry.retry_attempts_counter", mock_counter):
            from aethon_resilience.retry import retry_sync
            from aethon_resilience.policies import RetryPolicy

            retry_sync(flaky, policy=RetryPolicy(
                max_attempts=3, wait_seconds=0.01, wait_max_seconds=0.1,
            ))
            mock_counter.add.assert_called_once_with(3)

    @pytest.mark.asyncio
    async def test_retry_async_emits_counter_on_success(self) -> None:
        mock_counter = MagicMock()
        with patch("aethon_resilience.retry.retry_attempts_counter", mock_counter):
            from aethon_resilience.retry import retry_async

            async def ok() -> int:
                return 42

            result = await retry_async(ok)
            assert result.value == 42
            mock_counter.add.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_retry_async_emits_counter_on_failure(self) -> None:
        from aethon_resilience.exceptions import AllAttemptsFailedError
        from aethon_resilience.policies import RetryPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.retry.retry_attempts_counter", mock_counter):
            from aethon_resilience.retry import retry_async

            async def fail() -> None:
                raise ValueError("boom")

            with pytest.raises(AllAttemptsFailedError):
                await retry_async(
                    fail,
                    policy=RetryPolicy(max_attempts=2, wait_seconds=0.01, wait_max_seconds=0.1),
                )
            mock_counter.add.assert_called_once_with(2)


class TestBulkheadOtelEmission:
    """Verify resilience.bulkhead.rejected counter is emitted."""

    def test_bulkhead_sync_emits_on_rejection(self) -> None:
        import threading
        import time
        from aethon_resilience.bulkhead import Bulkhead
        from aethon_resilience.exceptions import BulkheadFullError
        from aethon_resilience.policies import BulkheadPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.bulkhead.bulkhead_rejected_counter", mock_counter):
            policy = BulkheadPolicy(max_concurrent=1, max_wait_seconds=0.0)
            bh = Bulkhead(policy)
            rejected = []

            def hold() -> None:
                with bh:
                    time.sleep(0.1)

            def try_enter() -> None:
                try:
                    with bh:
                        pass
                except BulkheadFullError:
                    rejected.append(True)

            t1 = threading.Thread(target=hold)
            t2 = threading.Thread(target=try_enter)
            t1.start()
            time.sleep(0.01)
            t2.start()
            t1.join()
            t2.join()

            assert len(rejected) == 1
            mock_counter.add.assert_called_once_with(1)

    def test_bulkhead_no_emission_on_success(self) -> None:
        from aethon_resilience.bulkhead import Bulkhead
        from aethon_resilience.policies import BulkheadPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.bulkhead.bulkhead_rejected_counter", mock_counter):
            with Bulkhead(BulkheadPolicy(max_concurrent=2)):
                pass
            mock_counter.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_async_bulkhead_emits_on_no_wait_rejection(self) -> None:
        import asyncio
        from aethon_resilience.bulkhead import AsyncBulkhead
        from aethon_resilience.exceptions import BulkheadFullError
        from aethon_resilience.policies import BulkheadPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.bulkhead.bulkhead_rejected_counter", mock_counter):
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

            mock_counter.add.assert_called_once_with(1)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    @pytest.mark.asyncio
    async def test_async_bulkhead_emits_on_wait_timeout(self) -> None:
        import asyncio
        from aethon_resilience.bulkhead import AsyncBulkhead
        from aethon_resilience.exceptions import BulkheadFullError
        from aethon_resilience.policies import BulkheadPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.bulkhead.bulkhead_rejected_counter", mock_counter):
            policy = BulkheadPolicy(max_concurrent=1, max_wait_seconds=0.05)
            bh = AsyncBulkhead(policy)

            async def hold() -> None:
                async with bh:
                    await asyncio.sleep(0.3)

            task = asyncio.create_task(hold())
            await asyncio.sleep(0.01)

            with pytest.raises(BulkheadFullError):
                async with bh:
                    pass

            mock_counter.add.assert_called_once_with(1)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


class TestRateLimiterOtelEmission:
    """Verify resilience.rate_limiter.rejected counter is emitted."""

    def test_rate_limiter_emits_on_rejection(self) -> None:
        from aethon_resilience.rate_limiter import RateLimiter
        from aethon_resilience.exceptions import RateLimitExceededError
        from aethon_resilience.policies import RateLimiterPolicy

        mock_counter = MagicMock()
        # Create a mock redis client that returns denial
        mock_redis = MagicMock()
        mock_script = MagicMock(return_value=[0, 0, 1000])
        mock_redis.register_script.return_value = mock_script

        with patch("aethon_resilience.rate_limiter.rate_limiter_rejected_counter", mock_counter):
            limiter = RateLimiter(mock_redis, RateLimiterPolicy())
            with pytest.raises(RateLimitExceededError):
                limiter.acquire_or_raise()
            mock_counter.add.assert_called_once_with(1)

    def test_rate_limiter_no_emission_on_allow(self) -> None:
        from aethon_resilience.rate_limiter import RateLimiter
        from aethon_resilience.policies import RateLimiterPolicy

        mock_counter = MagicMock()
        mock_redis = MagicMock()
        mock_script = MagicMock(return_value=[1, 9, 0])
        mock_redis.register_script.return_value = mock_script

        with patch("aethon_resilience.rate_limiter.rate_limiter_rejected_counter", mock_counter):
            limiter = RateLimiter(mock_redis, RateLimiterPolicy())
            result = limiter.acquire_or_raise()
            assert result.allowed is True
            mock_counter.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_async_rate_limiter_emits_on_rejection(self) -> None:
        from unittest.mock import AsyncMock
        from aethon_resilience.rate_limiter import AsyncRateLimiter
        from aethon_resilience.exceptions import RateLimitExceededError
        from aethon_resilience.policies import RateLimiterPolicy

        mock_counter = MagicMock()
        mock_redis = MagicMock()
        mock_script = AsyncMock(return_value=[0, 0, 1000])
        mock_redis.register_script.return_value = mock_script

        with patch("aethon_resilience.rate_limiter.rate_limiter_rejected_counter", mock_counter):
            limiter = AsyncRateLimiter(mock_redis, RateLimiterPolicy())
            with pytest.raises(RateLimitExceededError):
                await limiter.acquire_or_raise()
            mock_counter.add.assert_called_once_with(1)


class TestTimeoutOtelEmission:
    """Verify resilience.timeout.exceeded counter is emitted."""

    def test_timeout_sync_emits_on_exceeded(self) -> None:
        import time
        from aethon_resilience.timeout import timeout_sync
        from aethon_resilience.exceptions import TimeoutExceededError
        from aethon_resilience.policies import TimeoutPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.timeout.timeout_exceeded_counter", mock_counter):
            with pytest.raises(TimeoutExceededError):
                timeout_sync(
                    lambda: time.sleep(2.0),
                    policy=TimeoutPolicy(timeout_seconds=0.05),
                )
            mock_counter.add.assert_called_once_with(1)

    def test_timeout_sync_no_emission_on_success(self) -> None:
        from aethon_resilience.timeout import timeout_sync
        from aethon_resilience.policies import TimeoutPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.timeout.timeout_exceeded_counter", mock_counter):
            timeout_sync(lambda: 42, policy=TimeoutPolicy(timeout_seconds=1.0))
            mock_counter.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_timeout_async_emits_on_exceeded(self) -> None:
        import asyncio
        from aethon_resilience.timeout import timeout_async
        from aethon_resilience.exceptions import TimeoutExceededError
        from aethon_resilience.policies import TimeoutPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.timeout.timeout_exceeded_counter", mock_counter):
            async def slow() -> None:
                await asyncio.sleep(2.0)

            with pytest.raises(TimeoutExceededError):
                await timeout_async(slow, policy=TimeoutPolicy(timeout_seconds=0.05))
            mock_counter.add.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_timeout_async_no_emission_on_success(self) -> None:
        from aethon_resilience.timeout import timeout_async
        from aethon_resilience.policies import TimeoutPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.timeout.timeout_exceeded_counter", mock_counter):
            async def ok() -> int:
                return 42

            await timeout_async(ok, policy=TimeoutPolicy(timeout_seconds=1.0))
            mock_counter.add.assert_not_called()


class TestFallbackOtelEmission:
    """Verify resilience.fallback.invoked counter is emitted."""

    def test_fallback_sync_emits_on_invocation(self) -> None:
        from aethon_resilience.fallback import with_fallback
        from aethon_resilience.policies import FallbackPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.fallback.fallback_invoked_counter", mock_counter):
            policy = FallbackPolicy(
                fallback_fn=lambda: "fallback",
                exceptions=(ValueError,),
            )
            result = with_fallback(lambda: (_ for _ in ()).throw(ValueError("boom")), policy=policy)
            assert result == "fallback"
            mock_counter.add.assert_called_once_with(1)

    def test_fallback_sync_no_emission_on_success(self) -> None:
        from aethon_resilience.fallback import with_fallback
        from aethon_resilience.policies import FallbackPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.fallback.fallback_invoked_counter", mock_counter):
            policy = FallbackPolicy(fallback_fn=lambda: "fallback")
            result = with_fallback(lambda: 42, policy=policy)
            assert result == 42
            mock_counter.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_fallback_async_emits_on_async_fallback(self) -> None:
        from aethon_resilience.fallback import with_fallback_async
        from aethon_resilience.policies import FallbackPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.fallback.fallback_invoked_counter", mock_counter):
            async def fail() -> None:
                raise ValueError("boom")

            async def fb() -> str:
                return "async_fb"

            policy = FallbackPolicy(fallback_async_fn=fb, exceptions=(ValueError,))
            result = await with_fallback_async(fail, policy=policy)
            assert result == "async_fb"
            mock_counter.add.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_fallback_async_emits_on_sync_fallback(self) -> None:
        from aethon_resilience.fallback import with_fallback_async
        from aethon_resilience.policies import FallbackPolicy

        mock_counter = MagicMock()
        with patch("aethon_resilience.fallback.fallback_invoked_counter", mock_counter):
            async def fail() -> None:
                raise ValueError("boom")

            policy = FallbackPolicy(
                fallback_fn=lambda: "sync_fb",
                exceptions=(ValueError,),
            )
            result = await with_fallback_async(fail, policy=policy)
            assert result == "sync_fb"
            mock_counter.add.assert_called_once_with(1)


class TestOtelPresentBranch:
    """Cover the try-branch (lines 23-61) of _otel.py by mocking opentelemetry."""

    def test_otel_present_creates_real_instruments(self) -> None:
        """When opentelemetry is importable, _otel creates real meter instruments."""
        import importlib
        import sys
        from unittest.mock import MagicMock

        # Build a mock opentelemetry.metrics module
        mock_counter = MagicMock()
        mock_histogram = MagicMock()
        mock_meter = MagicMock()
        mock_meter.create_counter.return_value = mock_counter
        mock_meter.create_histogram.return_value = mock_histogram

        mock_metrics = MagicMock()
        mock_metrics.get_meter.return_value = mock_meter

        mock_otel = MagicMock()
        mock_otel.metrics = mock_metrics

        # Inject mock into sys.modules so import succeeds
        saved = {}
        for key in ("opentelemetry", "opentelemetry.metrics"):
            saved[key] = sys.modules.get(key)

        sys.modules["opentelemetry"] = mock_otel
        sys.modules["opentelemetry.metrics"] = mock_metrics

        try:
            import aethon_resilience._otel as otel_mod

            importlib.reload(otel_mod)

            # Verify the meter was created
            mock_metrics.get_meter.assert_called_once_with(
                "aethon.resilience", "0.1.0"
            )

            # Verify all 5 counters + 1 histogram were created
            assert mock_meter.create_counter.call_count == 5
            mock_meter.create_histogram.assert_called_once()

            # Verify HAS_OTEL is True when OTel is available
            assert otel_mod.HAS_OTEL is True

            # Verify the instruments are the mock objects (not NoOp)
            assert otel_mod.retry_attempts_counter is mock_counter
            assert otel_mod.call_duration_histogram is mock_histogram

            # Verify counter names
            counter_names = [
                call.kwargs.get("name", call.args[0] if call.args else None)
                for call in mock_meter.create_counter.call_args_list
            ]
            assert "resilience.retry.attempts" in counter_names
            assert "resilience.bulkhead.rejected" in counter_names
            assert "resilience.rate_limiter.rejected" in counter_names
            assert "resilience.timeout.exceeded" in counter_names
            assert "resilience.fallback.invoked" in counter_names

            histogram_name = mock_meter.create_histogram.call_args.kwargs.get(
                "name",
                mock_meter.create_histogram.call_args.args[0]
                if mock_meter.create_histogram.call_args.args
                else None,
            )
            assert histogram_name == "resilience.call.duration_ms"
        finally:
            # Restore original sys.modules state
            for key, val in saved.items():
                if val is None:
                    sys.modules.pop(key, None)
                else:
                    sys.modules[key] = val

            # Reload to restore NoOp state for remaining tests
            importlib.reload(otel_mod)


class TestResilientOtelEmission:
    """Verify resilience.call.duration_ms histogram is emitted."""

    def test_resilient_sync_emits_duration_on_success(self) -> None:
        from aethon_resilience.resilient import resilient

        mock_histogram = MagicMock()
        with patch("aethon_resilience.resilient.call_duration_histogram", mock_histogram):
            result = resilient(lambda: 42)
            assert result.value == 42
            mock_histogram.record.assert_called_once()
            duration = mock_histogram.record.call_args[0][0]
            assert duration >= 0

    def test_resilient_sync_emits_duration_on_failure(self) -> None:
        from aethon_resilience.resilient import resilient
        from aethon_resilience.exceptions import AllAttemptsFailedError
        from aethon_resilience.policies import RetryPolicy

        mock_histogram = MagicMock()
        with patch("aethon_resilience.resilient.call_duration_histogram", mock_histogram):
            with pytest.raises(AllAttemptsFailedError):
                resilient(
                    lambda: (_ for _ in ()).throw(ValueError("boom")),
                    retry_policy=RetryPolicy(max_attempts=1, wait_seconds=0.01),
                )
            mock_histogram.record.assert_called_once()
            duration = mock_histogram.record.call_args[0][0]
            assert duration >= 0

    @pytest.mark.asyncio
    async def test_resilient_async_emits_duration_on_success(self) -> None:
        from aethon_resilience.resilient import resilient_async

        mock_histogram = MagicMock()
        with patch("aethon_resilience.resilient.call_duration_histogram", mock_histogram):
            async def ok() -> int:
                return 42

            result = await resilient_async(ok)
            assert result.value == 42
            mock_histogram.record.assert_called_once()

    @pytest.mark.asyncio
    async def test_resilient_async_emits_duration_on_failure(self) -> None:
        from aethon_resilience.resilient import resilient_async
        from aethon_resilience.exceptions import AllAttemptsFailedError
        from aethon_resilience.policies import RetryPolicy

        mock_histogram = MagicMock()
        with patch("aethon_resilience.resilient.call_duration_histogram", mock_histogram):
            async def fail() -> None:
                raise ValueError("boom")

            with pytest.raises(AllAttemptsFailedError):
                await resilient_async(
                    fail,
                    retry_policy=RetryPolicy(max_attempts=1, wait_seconds=0.01),
                )
            mock_histogram.record.assert_called_once()
