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

__version__ = "0.1.0"

__all__ = [
    "__version__",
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
]
