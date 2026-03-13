"""Tiered error recovery with exponential backoff and retry."""
import asyncio
import random
import logging
from typing import Any, Callable, Optional, Type, Tuple

logger = logging.getLogger(__name__)


class TransientError(Exception):
    """Retry-able errors: rate limits, timeouts, temporary network issues."""
    pass


class PermanentError(Exception):
    """Not retry-able: invalid input, auth failure, missing tool."""
    pass


class MaxRetriesExceeded(Exception):
    """All retry attempts exhausted."""
    def __init__(self, attempts: int, last_error: Exception):
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(f"Failed after {attempts} attempts. Last error: {last_error}")


class ErrorRecovery:
    """Execute async functions with tiered error recovery.

    Usage:
        recovery = ErrorRecovery(max_retries=3, base_delay=2.0)
        result = await recovery.execute(some_async_fn, arg1, arg2)
    """

    def __init__(self, max_retries: int = 3, base_delay: float = 2.0,
                 max_delay: float = 60.0, jitter: bool = True,
                 timeout: Optional[float] = 120.0,
                 retryable_exceptions: Tuple[Type[Exception], ...] = (TransientError, asyncio.TimeoutError, ConnectionError, TimeoutError)):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.jitter = jitter
        self.timeout = timeout
        self.retryable_exceptions = retryable_exceptions

    async def execute(self, fn: Callable, *args: Any, **kwargs: Any) -> Any:
        """Execute with automatic retry on transient failures."""
        last_error = None

        for attempt in range(self.max_retries + 1):
            try:
                if self.timeout:
                    return await asyncio.wait_for(fn(*args, **kwargs), timeout=self.timeout)
                else:
                    return await fn(*args, **kwargs)

            except PermanentError:
                raise  # Never retry permanent errors

            except self.retryable_exceptions as e:
                last_error = e
                if attempt < self.max_retries:
                    delay = self._calculate_delay(attempt)
                    logger.warning(
                        f"Attempt {attempt + 1}/{self.max_retries + 1} failed: {e}. "
                        f"Retrying in {delay:.1f}s"
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"All {self.max_retries + 1} attempts failed. Last error: {e}")

            except Exception as e:
                # Unknown errors — treat as permanent by default
                logger.error(f"Unexpected error (not retrying): {type(e).__name__}: {e}")
                raise

        raise MaxRetriesExceeded(self.max_retries + 1, last_error)

    def _calculate_delay(self, attempt: int) -> float:
        """Exponential backoff with optional jitter."""
        delay = min(self.base_delay * (2 ** attempt), self.max_delay)
        if self.jitter:
            delay += random.uniform(0, delay * 0.1)
        return delay
