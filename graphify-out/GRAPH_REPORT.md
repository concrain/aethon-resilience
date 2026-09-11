# Graph Report - resilience  (2026-09-10)

## Corpus Check
- 36 files · ~8,516 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 389 nodes · 890 edges · 20 communities (13 shown, 2 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 146 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `a94aa5e7`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- resilient
- RateLimiterPolicy
- RetryPolicy
- aethon_resilience/__init__.py
- BulkheadPolicy
- FallbackPolicy
- CircuitBreakerProtocol
- aethon-resilience
- results.py
- resilient_async
- load_script
- conftest.py
- TestPackageInit
- test_otel.py
- aethon-resilience

## God Nodes (most connected - your core abstractions)
1. `RetryPolicy` - 43 edges
2. `RateLimiterPolicy` - 38 edges
3. `BulkheadPolicy` - 36 edges
4. `TimeoutPolicy` - 36 edges
5. `resilient()` - 36 edges
6. `FallbackPolicy` - 35 edges
7. `resilient_async()` - 27 edges
8. `RateLimiter` - 23 edges
9. `AsyncBulkhead` - 19 edges
10. `ResilienceError` - 19 edges

## Surprising Connections (you probably didn't know these)
- `TestResilientAsync` --uses--> `ResilienceError`  [INFERRED]
  tests/unit/test_resilient.py → src/aethon_resilience/exceptions.py
- `TestExceptionHierarchy` --uses--> `BulkheadFullError`  [INFERRED]
  tests/unit/test_exceptions.py → src/aethon_resilience/exceptions.py
- `TestAsyncRateLimiterIntegration` --uses--> `RateLimitExceededError`  [INFERRED]
  tests/integration/test_rate_limiter.py → src/aethon_resilience/exceptions.py
- `TestRateLimiterIntegration` --uses--> `RateLimitExceededError`  [INFERRED]
  tests/integration/test_rate_limiter.py → src/aethon_resilience/exceptions.py
- `TestRateLimiterOtelEmission` --uses--> `RateLimitExceededError`  [INFERRED]
  tests/unit/test_otel.py → src/aethon_resilience/exceptions.py

## Import Cycles
- None detected.

## Communities (20 total, 2 thin omitted)

### Community 0 - "resilient"
Cohesion: 0.06
Nodes (26): parametrize, RuntimeError, RateLimitExceededError, Resilience exception hierarchy. ResilienceError is the base for all resilience-…, Raised when the token bucket has insufficient tokens., Base exception for all resilience primitives., ResilienceError, Any (+18 more)

### Community 1 - "RateLimiterPolicy"
Cohesion: 0.08
Nodes (24): RateLimiterPolicy, Configuration for token-bucket rate limiter., AsyncRateLimiter, _get_script(), Any, RateLimiter, Rate limiter primitives using Redis Lua token bucket. Provides RateLimiter…, Acquire tokens or raise RateLimitExceededError (async). (+16 more)

### Community 2 - "RetryPolicy"
Cohesion: 0.09
Nodes (24): AllAttemptsFailedError, Raised when all retry attempts are exhausted., Configuration for retry behavior., RetryPolicy, Any, BaseException, Retry primitives wrapping tenacity. Provides retry_sync and retry_async that…, Build a tenacity retry predicate for the given exception types. (+16 more)

### Community 3 - "aethon_resilience/__init__.py"
Cohesion: 0.09
Nodes (24): Raised when the operation exceeds its time budget., TimeoutExceededError, aethon-resilience: Resilience primitives for Python services., _NoOpCounter, _NoOpHistogram, Any, Optional OpenTelemetry instrumentation for resilience primitives. Uses optional…, No-op counter when OTel is not installed. (+16 more)

### Community 4 - "BulkheadPolicy"
Cohesion: 0.10
Nodes (20): AsyncBulkhead, Bulkhead, BaseException, Bulkhead primitives -- concurrency limiters via semaphores. Provides Bulkhead…, Synchronous concurrency limiter using threading.Semaphore., Async concurrency limiter using asyncio.Semaphore., BulkheadFullError, Raised when the bulkhead semaphore is exhausted -- no capacity available. (+12 more)

### Community 5 - "FallbackPolicy"
Cohesion: 0.10
Nodes (19): Any, Fallback primitives -- execute a fallback function on failure. Provides…, Execute *fn*; on failure, invoke the fallback function. If no fallback_fn is…, Execute *fn* (async); on failure, invoke the async fallback. Uses…, with_fallback(), with_fallback_async(), FallbackPolicy, Frozen policy dataclasses for resilience primitives. Each policy is immutable… (+11 more)

### Community 6 - "CircuitBreakerProtocol"
Cohesion: 0.09
Nodes (13): Protocol, CircuitBreakerProtocol, Structural typing protocol for circuit breaker integration.…, Structural protocol for circuit breaker composition., Return True if the circuit is open (dependency unavailable)., Record a successful call., Record a failed call., FakeCircuitBreaker (+5 more)

### Community 7 - "aethon-resilience"
Cohesion: 0.13
Nodes (14): ADRs and references, aethon-resilience, Architecture, Circuit breaker integration, Compositor ordering, Configuration, Development, Exceptions (+6 more)

### Community 8 - "results.py"
Cohesion: 0.21
Nodes (8): Frozen result dataclasses for resilience primitives. Results carry the outcome…, Outcome of a retried call., Outcome of a full resilient() compositor call., ResilientResult, RetryResult, Unit tests for frozen result dataclasses., TestResilientResult, TestRetryResult

### Community 9 - "resilient_async"
Cohesion: 0.38
Nodes (4): Execute *fn* through the full resilience stack (async). Returns a…, resilient_async(), asyncio, TestResilientAsync

### Community 10 - "load_script"
Cohesion: 0.27
Nodes (5): load_script(), Lua script loader -- reads .lua files from the package via importlib.resources., Load a Lua script by name from the lua/ subdirectory., Unit tests for Lua script loader., TestLoadScript

### Community 11 - "conftest.py"
Cohesion: 0.28
Nodes (8): fixture, async_redis_client(), fake_redis_server(), Shared fixtures for integration tests -- TcpFakeServer with Lua support. Uses…, Session-scoped TcpFakeServer bound to an auto-assigned port., Per-test Redis client. Flushes DB after each test for isolation., Per-test async Redis client. Flushes DB after each test for isolation., redis_client()

### Community 13 - "test_otel.py"
Cohesion: 0.29
Nodes (3): Unit tests for OTel instrumentation hooks. Verifies that each resilience…, Verify no-op fallback when OTel is not installed., TestOtelNoOpFallback

## Knowledge Gaps
- **14 isolated node(s):** `aethon-resilience`, `What breaks without this?`, `Install`, `Quick start`, `Architecture` (+9 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 129 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `resilient()` connect `resilient` to `RateLimiterPolicy`, `RetryPolicy`, `aethon_resilience/__init__.py`, `BulkheadPolicy`, `FallbackPolicy`, `CircuitBreakerProtocol`, `results.py`?**
  _High betweenness centrality (0.096) - this node is a cross-community bridge._
- **Why does `RetryPolicy` connect `RetryPolicy` to `resilient`, `resilient_async`, `aethon_resilience/__init__.py`, `FallbackPolicy`?**
  _High betweenness centrality (0.091) - this node is a cross-community bridge._
- **Why does `FallbackPolicy` connect `FallbackPolicy` to `resilient`, `resilient_async`, `aethon_resilience/__init__.py`?**
  _High betweenness centrality (0.085) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `RetryPolicy` (e.g. with `resilient()` and `resilient_async()`) actually correct?**
  _`RetryPolicy` has 16 INFERRED edges - model-reasoned connections that need verification._
- **Are the 13 inferred relationships involving `RateLimiterPolicy` (e.g. with `AsyncRateLimiter` and `RateLimiter`) actually correct?**
  _`RateLimiterPolicy` has 13 INFERRED edges - model-reasoned connections that need verification._
- **Are the 15 inferred relationships involving `BulkheadPolicy` (e.g. with `AsyncBulkhead` and `Bulkhead`) actually correct?**
  _`BulkheadPolicy` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Are the 14 inferred relationships involving `TimeoutPolicy` (e.g. with `resilient()` and `resilient_async()`) actually correct?**
  _`TimeoutPolicy` has 14 INFERRED edges - model-reasoned connections that need verification._