"""Structural typing protocol for circuit breaker integration.

CircuitBreakerProtocol uses typing.Protocol so that any class with
the matching methods satisfies it -- no import dependency on
aethon-circuit-breaker is required.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class CircuitBreakerProtocol(Protocol):
    """Structural protocol for circuit breaker composition."""

    def is_open(self) -> bool:
        """Return True if the circuit is open (dependency unavailable)."""
        ...

    def record_success(self) -> None:
        """Record a successful call."""
        ...

    def record_failure(self) -> None:
        """Record a failed call."""
        ...
