"""Unit tests for CircuitBreakerProtocol structural typing."""

from aethon_resilience._protocols import CircuitBreakerProtocol


class FakeCircuitBreaker:
    """A minimal implementation satisfying CircuitBreakerProtocol."""

    def __init__(self) -> None:
        self._open = False

    def is_open(self) -> bool:
        return self._open

    def record_success(self) -> None:
        self._open = False

    def record_failure(self) -> None:
        self._open = True


class IncompleteBreaker:
    """Missing record_failure -- should NOT satisfy the protocol."""

    def is_open(self) -> bool:
        return False

    def record_success(self) -> None:
        pass


class TestCircuitBreakerProtocol:
    def test_satisfies_protocol(self) -> None:
        cb = FakeCircuitBreaker()
        assert isinstance(cb, CircuitBreakerProtocol)

    def test_incomplete_does_not_satisfy(self) -> None:
        cb = IncompleteBreaker()
        assert not isinstance(cb, CircuitBreakerProtocol)

    def test_protocol_methods_callable(self) -> None:
        cb = FakeCircuitBreaker()
        assert cb.is_open() is False
        cb.record_failure()
        assert cb.is_open() is True
        cb.record_success()
        assert cb.is_open() is False
