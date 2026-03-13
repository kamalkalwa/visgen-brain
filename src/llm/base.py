"""Abstract base class for LLM providers."""
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Optional
from dataclasses import dataclass


@dataclass
class LLMResponse:
    """Standardized response from any LLM provider."""
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    finish_reason: str
    raw_response: Any = None  # Provider-specific response object

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class BaseLLM(ABC):
    """Abstract interface that all LLM providers must implement."""

    def __init__(self, model: str, temperature: float = 0.7,
                 max_tokens: int = 4096, **kwargs):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.extra_config = kwargs

    @abstractmethod
    async def generate(self, prompt: str, **kwargs) -> LLMResponse:
        """Generate a text response."""
        ...

    @abstractmethod
    async def generate_json(self, prompt: str, schema: Optional[dict] = None,
                            **kwargs) -> dict:
        """Generate a JSON-structured response."""
        ...

    @abstractmethod
    async def generate_stream(self, prompt: str,
                              **kwargs) -> AsyncIterator[str]:
        """Generate a streaming text response."""
        ...

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(model={self.model!r})"
