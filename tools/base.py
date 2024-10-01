from abc import ABC, abstractmethod
from typing import Dict, Any

class Base(ABC):
    """Abstract base class for all tools."""

    @abstractmethod
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute the tool's action.

        Args:
            **kwargs: Tool-specific parameters.

        Returns:
            Dict[str, Any]: The result of the tool's action.
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """
        The name of the tool.

        Returns:
            str: The tool's name.
        """
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """
        A brief description of what the tool does.

        Returns:
            str: The tool's description.
        """
        pass