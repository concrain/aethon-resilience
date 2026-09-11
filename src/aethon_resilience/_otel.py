"""Optional OpenTelemetry instrumentation for resilience primitives.

Uses optional import pattern: when opentelemetry-api is not installed,
all metric operations become no-ops. Install with `pip install aethon-resilience[otel]`
to enable real metric emission.

Metrics declared (ADR-108 / epic requirements):
  - resilience.retry.attempts        (counter, unit=1)
  - resilience.bulkhead.rejected     (counter, unit=1)
  - resilience.rate_limiter.rejected  (counter, unit=1)
  - resilience.timeout.exceeded      (counter, unit=1)
  - resilience.fallback.invoked      (counter, unit=1)
  - resilience.call.duration_ms      (histogram, unit=ms)
"""

from __future__ import annotations

from typing import Any

try:
    from opentelemetry import metrics  # type: ignore[import-not-found]

    _meter = metrics.get_meter("aethon.resilience", "0.1.0")

    retry_attempts_counter = _meter.create_counter(
        name="resilience.retry.attempts",
        unit="1",
        description="Number of retry attempts executed",
    )

    bulkhead_rejected_counter = _meter.create_counter(
        name="resilience.bulkhead.rejected",
        unit="1",
        description="Number of requests rejected by bulkhead",
    )

    rate_limiter_rejected_counter = _meter.create_counter(
        name="resilience.rate_limiter.rejected",
        unit="1",
        description="Number of requests rejected by rate limiter",
    )

    timeout_exceeded_counter = _meter.create_counter(
        name="resilience.timeout.exceeded",
        unit="1",
        description="Number of operations that exceeded their timeout",
    )

    fallback_invoked_counter = _meter.create_counter(
        name="resilience.fallback.invoked",
        unit="1",
        description="Number of times fallback was invoked",
    )

    call_duration_histogram = _meter.create_histogram(
        name="resilience.call.duration_ms",
        unit="ms",
        description="Duration of resilient calls in milliseconds",
    )

    HAS_OTEL = True

except ImportError:

    class _NoOpCounter:
        """No-op counter when OTel is not installed."""

        def add(self, amount: int, attributes: dict[str, Any] | None = None) -> None:
            pass

    class _NoOpHistogram:
        """No-op histogram when OTel is not installed."""

        def record(self, amount: float, attributes: dict[str, Any] | None = None) -> None:
            pass

    retry_attempts_counter: Any = _NoOpCounter()
    bulkhead_rejected_counter: Any = _NoOpCounter()
    rate_limiter_rejected_counter: Any = _NoOpCounter()
    timeout_exceeded_counter: Any = _NoOpCounter()
    fallback_invoked_counter: Any = _NoOpCounter()
    call_duration_histogram: Any = _NoOpHistogram()

    HAS_OTEL = False
