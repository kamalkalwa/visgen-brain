"""Circuit breaker pattern for fault tolerance."""

import time
from enum import Enum
from typing import Optional


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(Exception):
    """Raised when attempting to call through an open circuit."""
    def __init__(self, message: str = "Circuit is open", retry_after: Optional[float] = None):
        super().__init__(message)
        self.retry_after = retry_after


class CircuitBreaker:
    """
    Circuit breaker that prevents cascading failures.

    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Failures exceeded threshold, requests are blocked
    - HALF_OPEN: After reset_timeout, allow one request to test recovery
    """

    def __init__(self, failure_threshold: int = 5, reset_timeout: float = 60.0, name: str = "default"):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.name = name
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None

    @property
    def state(self) -> CircuitState:
        """Get current state, auto-transitioning from OPEN to HALF_OPEN if timeout elapsed."""
        if self._state == CircuitState.OPEN and self._last_failure_time is not None:
            elapsed = time.monotonic() - self._last_failure_time
            if elapsed >= self.reset_timeout:
                self._state = CircuitState.HALF_OPEN
        return self._state

    @property
    def failure_count(self) -> int:
        return self._failure_count

    def record_success(self):
        """Record a successful call."""
        current_state = self.state
        if current_state == CircuitState.HALF_OPEN:
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._success_count = 1
        elif current_state == CircuitState.CLOSED:
            self._success_count += 1
            self._failure_count = 0

    def record_failure(self):
        """Record a failed call."""
        current_state = self.state
        if current_state == CircuitState.HALF_OPEN:
            self._state = CircuitState.OPEN
            self._last_failure_time = time.monotonic()
            self._failure_count += 1
        elif current_state == CircuitState.CLOSED:
            self._failure_count += 1
            if self._failure_count >= self.failure_threshold:
                self._state = CircuitState.OPEN
                self._last_failure_time = time.monotonic()

    def call_allowed(self) -> bool:
        """Check if a call is allowed in the current state."""
        current_state = self.state
        if current_state == CircuitState.CLOSED:
            return True
        elif current_state == CircuitState.HALF_OPEN:
            return True
        else:
            return False

    def ensure_call_allowed(self):
        """Raise CircuitOpenError if the circuit is open."""
        if not self.call_allowed():
            retry_after = None
            if self._last_failure_time is not None:
                elapsed = time.monotonic() - self._last_failure_time
                retry_after = max(0, self.reset_timeout - elapsed)
            raise CircuitOpenError(
                f"Circuit '{self.name}' is open",
                retry_after=retry_after
            )

    def reset(self):
        """Manually reset the circuit breaker to CLOSED state."""
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time = None
