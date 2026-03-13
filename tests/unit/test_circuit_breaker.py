"""Tests for CircuitBreaker resilience pattern."""

import time
import pytest
from src.resilience.circuit_breaker import CircuitBreaker, CircuitState, CircuitOpenError


class TestCircuitBreakerInitialState:
    """Test circuit breaker starts in correct initial state."""

    def test_starts_in_closed_state(self):
        cb = CircuitBreaker()
        assert cb.state == CircuitState.CLOSED, "Circuit breaker should start in CLOSED state"

    def test_starts_with_zero_failures(self):
        cb = CircuitBreaker()
        assert cb.failure_count == 0, "Circuit breaker should start with zero failures"

    def test_allows_calls_when_closed(self):
        cb = CircuitBreaker()
        assert cb.call_allowed() is True, "Calls should be allowed in CLOSED state"


class TestCircuitBreakerTransitions:
    """Test state transitions for circuit breaker."""

    def test_transitions_to_open_after_threshold_failures(self, circuit_breaker):
        """CLOSED -> OPEN after failure_threshold consecutive failures."""
        for _ in range(3):
            circuit_breaker.record_failure()

        assert circuit_breaker.state == CircuitState.OPEN, (
            "Circuit should be OPEN after reaching failure threshold"
        )

    def test_stays_closed_below_threshold(self, circuit_breaker):
        """CLOSED stays CLOSED when failures are below threshold."""
        circuit_breaker.record_failure()
        circuit_breaker.record_failure()

        assert circuit_breaker.state == CircuitState.CLOSED, (
            "Circuit should stay CLOSED below failure threshold"
        )

    def test_open_state_raises_circuit_open_error(self, circuit_breaker):
        """OPEN state should raise CircuitOpenError when ensure_call_allowed is called."""
        for _ in range(3):
            circuit_breaker.record_failure()

        with pytest.raises(CircuitOpenError) as exc_info:
            circuit_breaker.ensure_call_allowed()

        assert "test" in str(exc_info.value), "Error should include circuit name"

    def test_open_state_blocks_calls(self, circuit_breaker):
        """OPEN state should not allow calls."""
        for _ in range(3):
            circuit_breaker.record_failure()

        assert circuit_breaker.call_allowed() is False, "Calls should be blocked in OPEN state"

    def test_transitions_to_half_open_after_timeout(self):
        """OPEN -> HALF_OPEN after reset_timeout elapses."""
        cb = CircuitBreaker(failure_threshold=2, reset_timeout=0.05)
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        time.sleep(0.06)

        assert cb.state == CircuitState.HALF_OPEN, (
            "Circuit should transition to HALF_OPEN after reset timeout"
        )

    def test_half_open_allows_calls(self):
        """HALF_OPEN state should allow calls (to test recovery)."""
        cb = CircuitBreaker(failure_threshold=2, reset_timeout=0.05)
        cb.record_failure()
        cb.record_failure()

        time.sleep(0.06)

        assert cb.call_allowed() is True, "Calls should be allowed in HALF_OPEN state"

    def test_half_open_to_closed_on_success(self):
        """HALF_OPEN -> CLOSED on successful call."""
        cb = CircuitBreaker(failure_threshold=2, reset_timeout=0.05)
        cb.record_failure()
        cb.record_failure()

        time.sleep(0.06)
        assert cb.state == CircuitState.HALF_OPEN

        cb.record_success()

        assert cb.state == CircuitState.CLOSED, (
            "Circuit should transition to CLOSED after success in HALF_OPEN"
        )
        assert cb.failure_count == 0, "Failure count should reset on transition to CLOSED"

    def test_half_open_to_open_on_failure(self):
        """HALF_OPEN -> OPEN on failed call."""
        cb = CircuitBreaker(failure_threshold=2, reset_timeout=0.05)
        cb.record_failure()
        cb.record_failure()

        time.sleep(0.06)
        assert cb.state == CircuitState.HALF_OPEN

        cb.record_failure()

        assert cb.state == CircuitState.OPEN, (
            "Circuit should transition back to OPEN after failure in HALF_OPEN"
        )

    def test_success_in_closed_resets_failure_count(self, circuit_breaker):
        """Success in CLOSED state should reset the failure counter."""
        circuit_breaker.record_failure()
        circuit_breaker.record_failure()
        assert circuit_breaker.failure_count == 2

        circuit_breaker.record_success()
        assert circuit_breaker.failure_count == 0, (
            "Failure count should reset to 0 after success in CLOSED state"
        )


class TestCircuitBreakerReset:
    """Test manual reset functionality."""

    def test_reset_returns_to_closed(self, circuit_breaker):
        for _ in range(3):
            circuit_breaker.record_failure()
        assert circuit_breaker.state == CircuitState.OPEN

        circuit_breaker.reset()
        assert circuit_breaker.state == CircuitState.CLOSED
        assert circuit_breaker.failure_count == 0

    def test_circuit_open_error_has_retry_after(self):
        cb = CircuitBreaker(failure_threshold=1, reset_timeout=30.0)
        cb.record_failure()

        with pytest.raises(CircuitOpenError) as exc_info:
            cb.ensure_call_allowed()

        assert exc_info.value.retry_after is not None
        assert exc_info.value.retry_after > 0
