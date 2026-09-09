"""Frozen result dataclasses for resilience primitives.

Results carry the outcome metadata of a resilience-wrapped call.
All are immutable (frozen=True).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RetryResult:
    """Outcome of a retried call."""

    value: Any
    attempts: int
    total_wait_seconds: float


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    """Outcome of a rate-limit check."""

    allowed: bool
    tokens_remaining: int
    retry_after_seconds: float


@dataclass(frozen=True, slots=True)
class ResilientResult:
    """Outcome of a full resilient() compositor call."""

    value: Any
    attempts: int
    duration_ms: float
    fallback_used: bool
