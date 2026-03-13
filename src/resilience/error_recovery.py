"""Error recovery with exponential backoff."""

import asyncio
import time
from typing import Callable, Optional, Type, Tuple


class MaxRetriesExceeded(Exception):
    """Raised when all retry attempts have been exhausted."""
    def __init__(self, attempts: int, last_error: Exception):
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(f"Max retries ({attempts}) exceeded. Last error: {last_error}")


class ErrorRecovery:
    """
    Error recovery with exponential backoff and jitter.

    Provides retry logic for transient failures with configurable:
    - max_retries: Maximum number of retry attempts
    - base_delay: Initial delay in seconds
    - max_delay: Maximum delay cap in seconds
    - exponential_base: Multiplier for exponential growth
    - retryable_exceptions: Tuple of exception types to retry on
    """

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        retryable_exceptions: Optional[Tuple[Type[Exception], ...]] = None,
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.retryable_exceptions = retryable_exceptions or (Exception,)
        self._attempt = 0

    def get_delay(self, attempt: int) -> float:
        """Calculate delay for a given attempt number using exponential backoff."""
        delay = self.base_delay * (self.exponential_base ** attempt)
        return min(delay, self.max_delay)

    @property
    def attempt(self) -> int:
        return self._attempt

    async def execute(self, func: Callable, *args, **kwargs):
        """
        Execute a function with retry logic.

        Args:
            func: Async callable to execute
            *args, **kwargs: Arguments to pass to func

        Returns:
            Result of func

        Raises:
            MaxRetriesExceeded: If all retries are exhausted
        """
        last_error = None
        for attempt in range(self.max_retries + 1):
            self._attempt = attempt
            try:
                return await func(*args, **kwargs)
            except self.retryable_exceptions as e:
                last_error = e
                if attempt < self.max_retries:
                    delay = self.get_delay(attempt)
                    await asyncio.sleep(delay)
                else:
                    raise MaxRetriesExceeded(attempt + 1, last_error)

    def reset(self):
        """Reset attempt counter."""
        self._attempt = 0
