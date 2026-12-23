# aethon-resilience

Resilience primitives for Python services -- retry, bulkhead, rate limiter, timeout, fallback, and a compositor that applies them in canonical order.

## What breaks without this?

Services calling external dependencies (APIs, databases, message brokers) have no protection against transient failures, overload, or cascading timeouts. Each service reimplements retry loops, semaphore guards, and rate limiting ad-hoc, leading to inconsistent failure handling and silent degradation.

## Install

This package is part of the aethon sidecar family. Clone it beside the other packages with the one-command bootstrap in the [aethon-chassis README](https://github.com/concrain/aethon-chassis#workspace-layout), then add it to your `pixi.toml` as a path dependency:

```toml
[pypi-dependencies]
aethon-resilience = { path = "../resilience", editable = true }
```

Or take it through the chassis, which re-exports every sidecar from one install:

```toml
[pypi-dependencies]
aethon-chassis = { path = "../chassis", editable = true }
```

Source: https://github.com/concrain/aethon-resilience

## Quick start

```python
from aethon_resilience import (
    resilient,
    RetryPolicy,
    TimeoutPolicy,
    BulkheadPolicy,
)

result = resilient(
    my_api_call,
    arg1, arg2,
    retry_policy=RetryPolicy(max_attempts=3, wait_seconds=0.5),
    timeout_policy=TimeoutPolicy(timeout_seconds=5.0),
    bulkhead_policy=BulkheadPolicy(max_concurrent=10),
)
print(result.value, result.attempts, result.duration_ms)
```

## Architecture

```mermaid
flowchart LR
    subgraph Compositor["resilient() / resilient_async()"]
        direction TB
        RL[Rate Limiter] --> CB[Circuit Breaker Check]
        CB --> BH[Bulkhead]
        BH --> TO[Timeout]
        TO --> RT[Retry]
        RT --> FB[Fallback]
        FB --> REC[CB Record]
    end

    Caller --> Compositor
    Compositor --> Target["Target fn()"]

    subgraph Redis["Redis (token bucket)"]
        LUA[token_bucket.lua]
    end

    RL -.-> LUA
```

## Primitives

| Primitive | Sync | Async | Policy |
|-----------|------|-------|--------|
| Retry | `retry_sync()` | `retry_async()` | `RetryPolicy` |
| Bulkhead | `Bulkhead` | `AsyncBulkhead` | `BulkheadPolicy` |
| Rate Limiter | `RateLimiter` | `AsyncRateLimiter` | `RateLimiterPolicy` |
| Timeout | `timeout_sync()` | `timeout_async()` | `TimeoutPolicy` |
| Fallback | `with_fallback()` | `with_fallback_async()` | `FallbackPolicy` |
| Compositor | `resilient()` | `resilient_async()` | All of the above |

## Compositor ordering

The `resilient()` compositor applies primitives in a fixed order:

1. **Rate limiter** -- reject early if over budget (Redis Lua token bucket)
2. **Circuit breaker** -- skip if dependency is known-bad (structural typing via `CircuitBreakerProtocol`)
3. **Bulkhead** -- cap concurrency of actual work
4. **Timeout** -- bound each individual attempt
5. **Retry** -- retry timeout-bounded attempts with exponential backoff
6. **Fallback** -- catch exhausted retries
7. **Circuit breaker record** -- record success/failure for future calls

## Exceptions

| Exception | Raised by |
|-----------|-----------|
| `ResilienceError` | Base class for all resilience exceptions |
| `AllAttemptsFailedError` | `retry_sync`, `retry_async` |
| `BulkheadFullError` | `Bulkhead`, `AsyncBulkhead` |
| `RateLimitExceededError` | `RateLimiter.acquire_or_raise()` |
| `TimeoutExceededError` | `timeout_sync`, `timeout_async` |

## Rate limiter (Redis Lua)

The rate limiter uses an atomic Lua token-bucket script (`lua/token_bucket.lua`):
- Atomic refill + consume in a single Redis EVAL
- TTL = `ceil(max_tokens / refill_rate) + 60` seconds
- Requires a Redis client (`redis.Redis` or `redis.asyncio.Redis`)

```python
from aethon_resilience import RateLimiter, RateLimiterPolicy

limiter = RateLimiter(redis_client, RateLimiterPolicy(max_tokens=100, refill_rate=10.0))
result = limiter.acquire()
if result.allowed:
    do_work()
```

## Circuit breaker integration

Uses structural typing (`CircuitBreakerProtocol`) -- any class with `is_open()`, `record_success()`, and `record_failure()` methods satisfies it. No import dependency on `aethon-circuit-breaker`.

## Configuration

All primitives are configured via frozen dataclasses (policies). Policies are pure data with no behavior.

| Policy | Key fields |
|--------|-----------|
| `RetryPolicy` | `max_attempts`, `wait_seconds`, `wait_max_seconds`, `exponential_base`, `retryable_exceptions` |
| `BulkheadPolicy` | `max_concurrent`, `max_wait_seconds` |
| `RateLimiterPolicy` | `max_tokens`, `refill_rate`, `key_prefix` |
| `TimeoutPolicy` | `timeout_seconds` |
| `FallbackPolicy` | `fallback_fn`, `fallback_async_fn`, `exceptions` |

## OTel Metrics

All metrics are optional -- install with `pip install aethon-resilience[otel]` to enable.
When `opentelemetry-api` is not installed, all metric operations are no-ops.

Meter name: `aethon.resilience`

| Metric | Type | Unit | Emitted by | Description |
|--------|------|------|------------|-------------|
| `resilience.retry.attempts` | counter | 1 | `retry.py` | Number of retry attempts executed |
| `resilience.bulkhead.rejected` | counter | 1 | `bulkhead.py` | Requests rejected by bulkhead (semaphore full) |
| `resilience.rate_limiter.rejected` | counter | 1 | `rate_limiter.py` | Requests rejected by rate limiter (token bucket empty) |
| `resilience.timeout.exceeded` | counter | 1 | `timeout.py` | Operations that exceeded their timeout |
| `resilience.fallback.invoked` | counter | 1 | `fallback.py` | Times fallback was invoked after primary failure |
| `resilience.call.duration_ms` | histogram | ms | `resilient.py` | Duration of resilient compositor calls |

## Development

```bash
pixi install
pixi run test        # 118 tests, 99% coverage
pixi run lint        # ruff
pixi run typecheck   # pyright
```

## ADRs and references

- [ADR-108: Resilience Sidecar Library](../../../brain/architecture/decisions/ADR-108-resilience-sidecar-library.md) -- three-layer caller-side primitives (Python sidecar + shell wrappers + JS workflow lib)
- Tool decisions: tenacity (retry), fakeredis[lua] (test), Redis Lua (rate limiter)
- Pattern source: aethon-deadlock (three-layer Lua bridge, ADR-093)
- Protocol: `CircuitBreakerProtocol` (structural typing, no import dep)

<!-- last-verified: 2026-09-10T00:00:00Z -->

## License

MIT. See [LICENSE](LICENSE).
