"""Unit tests for the resilience exception hierarchy."""

import pytest

from aethon_resilience.exceptions import (
    AllAttemptsFailedError,
    BulkheadFullError,
    RateLimitExceededError,
    ResilienceError,
    TimeoutExceededError,
)


class TestExceptionHierarchy:
    """All resilience exceptions descend from ResilienceError and RuntimeError."""

    @pytest.mark.parametrize(
        "exc_class",
        [
            BulkheadFullError,
            RateLimitExceededError,
            TimeoutExceededError,
            AllAttemptsFailedError,
        ],
    )
    def test_subclass_of_resilience_error(self, exc_class: type[ResilienceError]) -> None:
        assert issubclass(exc_class, ResilienceError)

    @pytest.mark.parametrize(
        "exc_class",
        [
            ResilienceError,
            BulkheadFullError,
            RateLimitExceededError,
            TimeoutExceededError,
            AllAttemptsFailedError,
        ],
    )
    def test_subclass_of_runtime_error(self, exc_class: type[RuntimeError]) -> None:
        assert issubclass(exc_class, RuntimeError)

    @pytest.mark.parametrize(
        "exc_class",
        [
            BulkheadFullError,
            RateLimitExceededError,
            TimeoutExceededError,
            AllAttemptsFailedError,
        ],
    )
    def test_catch_as_resilience_error(self, exc_class: type[ResilienceError]) -> None:
        with pytest.raises(ResilienceError):
            raise exc_class("test")

    def test_catch_as_runtime_error(self) -> None:
        with pytest.raises(RuntimeError):
            raise ResilienceError("test")

    @pytest.mark.parametrize(
        "exc_class",
        [
            ResilienceError,
            BulkheadFullError,
            RateLimitExceededError,
            TimeoutExceededError,
            AllAttemptsFailedError,
        ],
    )
    def test_message_preserved(self, exc_class: type[ResilienceError]) -> None:
        err = exc_class("something went wrong")
        assert str(err) == "something went wrong"
