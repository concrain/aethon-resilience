# Changelog

All notable changes to aethon-resilience will be documented in this file.

## [0.1.0] - 2026-09-10

### Added
- Core resilience primitives: retry (sync/async), bulkhead (sync/async), rate limiter (sync/async via Redis Lua), timeout (sync/async), fallback (sync/async)
- Compositor (`resilient`/`resilient_async`) orchestrating primitives in order: rate_limiter -> circuit_breaker -> bulkhead -> retry -> timeout -> call
- Policy dataclasses: RetryPolicy, BulkheadPolicy, RateLimiterPolicy, TimeoutPolicy, FallbackPolicy
- Result dataclasses: RetryResult, RateLimitResult, ResilientResult
- CircuitBreakerProtocol for structural typing with external circuit breaker packages
- Exception hierarchy: ResilienceError, BulkheadFullError, RateLimitExceededError, TimeoutExceededError, AllAttemptsFailedError
- Lua token bucket script for Redis-backed rate limiting
- Optional OTel instrumentation via `pip install aethon-resilience[otel]` extra
- Six OTel metrics: resilience.retry.attempts, resilience.bulkhead.rejected, resilience.rate_limiter.rejected, resilience.timeout.exceeded, resilience.fallback.invoked, resilience.call.duration_ms
- PEP 561 py.typed marker
- 151 tests (unit + integration), 97.35% coverage
- TcpFakeServer integration test fixtures
- README with Mermaid architecture diagram, OTel metrics table, ADR-108 reference
