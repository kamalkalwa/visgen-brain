"""Circuit breaker pattern to prevent cascading failures."""
import time
import asyncio
import logging
from enum import Enum
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject all calls
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitOpenError(Exception):
    """Raised when circuit breaker is open and call is rejected."""
    def __init__(self, name: str, reset_in: float):
        self.name = name
        self.reset_in = reset_in
        super().__init__(f"Circuit breaker '{name}' is open. Resets in {reset_in:.1f}s")


class CircuitBreaker:
    """Circuit breaker that opens after repeated failures.

    Usage:
        breaker = CircuitBreaker("llm_api", failure_threshold=5, reset_timeout=60)
        result = await breaker.call(some_async_function, arg1, arg2)
    """

    def __init__(self, name: str, failure_threshold: int = 5,
                 reset_timeout: float = 60.0, half_open_max_calls: int = 1):
        self.name = name
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.half_open_max_calls = half_open_max_calls

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[float] = None
        self.half_open_calls = 0
        self._lock = asyncio.Lock()

    async def call(self, fn: Callable, *args: Any, **kwargs: Any) -> Any:
        """Execute function through the circuit breaker."""
        async with self._lock:
            self._check_state_transition()

            if self.state == CircuitState.OPEN:
                reset_in = self.reset_timeout - (time.time() - self.last_failure_time)
                raise CircuitOpenError(self.name, max(0, reset_in))

            if self.state == CircuitState.HALF_OPEN and self.half_open_calls >= self.half_open_max_calls:
                raise CircuitOpenError(self.name, self.reset_timeout)

        try:
            result = await fn(*args, **kwargs)
            await self._on_success()
            return result
        except Exception as e:
            await self._on_failure(e)
            raise

    def _check_state_transition(self):
        """Check if circuit should transition between states."""
        if self.state == CircuitState.OPEN and self.last_failure_time:
            if time.time() - self.last_failure_time >= self.reset_timeout:
                logger.info(f"Circuit '{self.name}': OPEN -> HALF_OPEN (reset timeout elapsed)")
                self.state = CircuitState.HALF_OPEN
                self.half_open_calls = 0

    async def _on_success(self):
        async with self._lock:
            if self.state == CircuitState.HALF_OPEN:
                logger.info(f"Circuit '{self.name}': HALF_OPEN -> CLOSED (success)")
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.half_open_calls = 0
            self.success_count += 1

    async def _on_failure(self, error: Exception):
        async with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.time()

            if self.state == CircuitState.HALF_OPEN:
                logger.warning(f"Circuit '{self.name}': HALF_OPEN -> OPEN (failure during probe)")
                self.state = CircuitState.OPEN
            elif self.failure_count >= self.failure_threshold:
                logger.warning(f"Circuit '{self.name}': CLOSED -> OPEN (threshold {self.failure_threshold} reached)")
                self.state = CircuitState.OPEN

    @property
    def is_open(self) -> bool:
        return self.state == CircuitState.OPEN

    def reset(self):
        """Manually reset the circuit breaker."""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None
        self.half_open_calls = 0

    def get_stats(self) -> dict:
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "failure_threshold": self.failure_threshold,
        }
