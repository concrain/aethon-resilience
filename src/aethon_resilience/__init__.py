"""aethon-resilience: Resilience primitives for Python services."""

from .exceptions import (
    AllAttemptsFailedError,
    BulkheadFullError,
    RateLimitExceededError,
    ResilienceError,
    TimeoutExceededError,
)
from .policies import (
    BulkheadPolicy,
    FallbackPolicy,
    RateLimiterPolicy,
    RetryPolicy,
    TimeoutPolicy,
)
from .results import RateLimitResult, ResilientResult, RetryResult
from ._protocols import CircuitBreakerProtocol
from .retry import retry_sync, retry_async
from .bulkhead import Bulkhead, AsyncBulkhead
from .rate_limiter import RateLimiter, AsyncRateLimiter
from .timeout import timeout_sync, timeout_async
from .fallback import with_fallback, with_fallback_async
from .resilient import resilient, resilient_async
from ._otel import HAS_OTEL

__version__ = "0.1.0"

__all__ = [
    "__version__",
    # OTel
    "HAS_OTEL",
    # Exceptions
    "ResilienceError",
    "AllAttemptsFailedError",
    "BulkheadFullError",
    "RateLimitExceededError",
    "TimeoutExceededError",
    # Policies
    "BulkheadPolicy",
    "FallbackPolicy",
    "RateLimiterPolicy",
    "RetryPolicy",
    "TimeoutPolicy",
    # Results
    "RateLimitResult",
    "ResilientResult",
    "RetryResult",
    # Protocols
    "CircuitBreakerProtocol",
    # Primitives -- sync
    "retry_sync",
    "Bulkhead",
    "RateLimiter",
    "timeout_sync",
    "with_fallback",
    "resilient",
    # Primitives -- async
    "retry_async",
    "AsyncBulkhead",
    "AsyncRateLimiter",
    "timeout_async",
    "with_fallback_async",
    "resilient_async",
]
