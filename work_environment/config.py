"""Module for managing configuration settings."""

from typing import Any, Dict, Optional, List

# Constants should be in ALL_CAPS
DEFAULT_CONFIG: Dict[str, Any] = {
    'MAX_TEAM_SIZE': 15,
    'MAX_DEPARTMENT_TEAMS': 10,
    'MAX_ORGANIZATION_DEPARTMENTS': 20,
    'MAX_AGENT_TASKS': 5,
    'MAX_PROJECT_TASKS': 1000,
    'COGNITIVE_LOAD_THRESHOLD': 0.8,
    'FATIGUE_THRESHOLD': 0.7,
    'TASK_COMPLEXITY_RANGE': (1, 10),
    'PERSONALITY_TRAIT_RANGE': (0.0, 1.0),
}

# Global variables should be avoided, but if necessary, prefix with an underscore
_config: Dict[str, Any] = DEFAULT_CONFIG.copy()


def get_config(key: str, default: Any = None) -> Any:
    """
    Get a configuration value (case-insensitive).

    Args:
        key: The configuration key.
        default: The default value to return if the key is not found.

    Returns:
        The configuration value if found, otherwise the default value.

    Raises:
        KeyError: If the key is not found in the configuration and no default is provided.
    """
    upper_key = key.upper()
    try:
        return _config[upper_key]
    except KeyError:
        if default is not None:
            return default
        raise KeyError(f"Configuration key '{key}' not found") from None


def update_config(key: str, value: Any) -> None:
    """
    Update a configuration value (case-insensitive).

    Args:
        key: The configuration key.
        value: The new value.

    Raises:
        KeyError: If the key is not found in the configuration.
    """
    upper_key = key.upper()
    if upper_key not in _config:
        raise KeyError(f"Configuration key '{key}' not found")
    _config[upper_key] = value


def get_config_or_default(key: str, default: Any) -> Any:
    """
    Get a configuration value or return a default if not found (case-insensitive).

    Args:
        key: The configuration key.
        default: The default value to return if the key is not found.

    Returns:
        The configuration value if found, otherwise the default value.
    """
    return _config.get(key.upper(), default)


def reset_config() -> None:
    """Reset the configuration to its default values."""
    global _config
    _config = DEFAULT_CONFIG.copy()


# Optional: Add type hints for the module's public API
__all__: List[str] = ['get_config', 'update_config', 'get_config_or_default', 'reset_config']