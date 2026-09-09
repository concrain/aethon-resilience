"""Resilience exception hierarchy.

ResilienceError is the base for all resilience-specific failures.
Each primitive raises its own subclass so callers can catch granularly.
"""


class ResilienceError(RuntimeError):
    """Base exception for all resilience primitives."""


class BulkheadFullError(ResilienceError):
    """Raised when the bulkhead semaphore is exhausted -- no capacity available."""


class RateLimitExceededError(ResilienceError):
    """Raised when the token bucket has insufficient tokens."""


class TimeoutExceededError(ResilienceError):
    """Raised when the operation exceeds its time budget."""


class AllAttemptsFailedError(ResilienceError):
    """Raised when all retry attempts are exhausted."""
