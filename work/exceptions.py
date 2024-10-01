"""Custom exceptions for the work management system."""

from typing import Any


class WorkManagementError(Exception):
    """Base exception for the work management system."""

    def __init__(self, message: str, *args: Any) -> None:
        """
        Initialize the WorkManagementError.

        Args:
            message: The error message.
            *args: Additional arguments to be passed to the base Exception class.
        """
        super().__init__(message, *args)
        self.message = message


class ValidationError(WorkManagementError):
    """Raised when a validation check fails."""


class ResourceNotFoundError(WorkManagementError):
    """Raised when a requested resource is not found."""


class PermissionError(WorkManagementError):
    """Raised when an action is not permitted."""


class ConcurrencyError(WorkManagementError):
    """Raised when a concurrency issue occurs."""


class ConfigurationError(WorkManagementError):
    """Raised when there's an issue with the system configuration."""