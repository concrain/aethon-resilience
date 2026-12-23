# aethon-resilience

Stateless resilience primitives for Python services: retry, bulkhead, rate limiter, timeout, fallback, and one function that composes them in a sane order. Sync and async. Optional OpenTelemetry metrics.

![Python 3.13](https://img.shields.io/badge/python-3.13-blue) ![pixi](https://img.shields.io/badge/built%20with-pixi-yellow) ![MIT](https://img.shields.io/badge/license-MIT-green)

## What this solves

Every call to a database, broker or third-party API needs the same five protections, and the order you apply them in matters: a retry *inside* a timeout behaves nothing like a timeout *inside* a retry. Most codebases grow five slightly different versions of each, applied in five different orders. This package gives you each primitive on its own, as a frozen policy dataclass plus a function, and a compositor that fixes the order so you stop thinking about it.

## Install

```toml
# pixi.toml
[pypi-dependencies]
aethon-resilience = { path = "../resilience", editable = true }
```

Part of the [aethon sidecar family](https://github.com/concrain/aethon-chassis); the chassis README has a one-command bootstrap that clones every package into the expected layout. The rate limiter needs a Redis client; everything else is dependency-free. Metrics need `opentelemetry-api` (extra `otel`).

## Quick start

```python
from aethon_resilience import resilient, RetryPolicy, TimeoutPolicy, BulkheadPolicy

result = resilient(
    fetch_quote, "USDBRL",
    retry_policy=RetryPolicy(max_attempts=3, wait_seconds=0.5),
    timeout_policy=TimeoutPolicy(timeout_seconds=5.0),
    bulkhead_policy=BulkheadPolicy(max_concurrent=10),
)
result.value, result.attempts, result.duration_ms
```

`resilient_async` is the same call for coroutines. Each primitive is also usable alone:

```python
from aethon_resilience import retry_sync, RetryPolicy, RateLimiter, RateLimiterPolicy

retry_sync(fetch_quote, "USDBRL", policy=RetryPolicy(max_attempts=5))

limiter = RateLimiter(redis_client, RateLimiterPolicy(max_tokens=100, refill_rate=10.0))
if limiter.acquire().allowed:
    do_work()
```

## How it works

The compositor wraps the call in this order, outermost first. Anything you leave out is skipped.

```mermaid
flowchart TD
    call["resilient(fn, …)"] --> rl[rate limiter · Redis token bucket]
    rl --> cb{circuit open?}
    cb -- yes --> skip[fail fast]
    cb -- no --> bh[bulkhead · cap concurrency]
    bh --> rt[retry · exponential backoff]
    rt --> to[timeout · per attempt]
    to --> fn["fn(*args)"]
    fn -- ok --> rec[record success] --> out[ResilientResult]
    fn -- exhausted --> fb[fallback] --> rec2[record failure] --> out
```

The circuit breaker is duck-typed: anything with `is_open()`, `record_success()` and `record_failure()` satisfies `CircuitBreakerProtocol`. [aethon-circuit-breaker](https://github.com/concrain/aethon-circuit-breaker) fits, but there is no import dependency on it.

## Primitives

| Primitive | Sync | Async | Policy fields |
|---|---|---|---|
| Retry | `retry_sync` | `retry_async` | `max_attempts=3`, `wait_seconds=1.0`, `wait_max_seconds=60`, `exponential_base=2.0`, `retryable_exceptions` |
| Bulkhead | `Bulkhead` | `AsyncBulkhead` | `max_concurrent`, `max_wait_seconds` |
| Rate limiter | `RateLimiter` | `AsyncRateLimiter` | `max_tokens`, `refill_rate`, `key_prefix` |
| Timeout | `timeout_sync` | `timeout_async` | `timeout_seconds` |
| Fallback | `with_fallback` | `with_fallback_async` | `fallback_fn` / `fallback_async_fn`, `exceptions` |
| Compositor | `resilient` | `resilient_async` | all of the above, plus `redis_client`, `rate_limiter_key`, `circuit_breaker` |

The rate limiter is one Lua script (`lua/token_bucket.lua`): refill and consume happen in a single `EVAL`, so it is correct across replicas. The bucket key expires after `ceil(max_tokens / refill_rate) + 60` seconds of inactivity.

## Errors

| Exception | Raised by |
|---|---|
| `ResilienceError` | base class |
| `AllAttemptsFailedError` | retry, after the last attempt |
| `BulkheadFullError` | bulkhead, when `max_wait_seconds` passes with no slot |
| `RateLimitExceededError` | `RateLimiter.acquire_or_raise()` |
| `TimeoutExceededError` | timeout |

## Metrics

With `opentelemetry-api` installed, meter `aethon.resilience` emits counters `resilience.retry.attempts`, `resilience.bulkhead.rejected`, `resilience.rate_limiter.rejected`, `resilience.timeout.exceeded`, `resilience.fallback.invoked`, and the histogram `resilience.call.duration_ms`. Without it every metric call is a no-op; check `HAS_OTEL` if you care.

## Development

```bash
pixi install
pixi run test        # pytest against fakeredis[lua]; no Redis needed
pixi run lint        # ruff
pixi run typecheck   # pyright
```

## License

MIT. See [LICENSE](LICENSE).
