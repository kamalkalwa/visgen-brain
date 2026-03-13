"""Base LLM abstraction layer."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class LLMPurpose(Enum):
    """Purpose categories for LLM usage."""
    PLANNING = "planning"
    REASONING = "reasoning"
    EXECUTION = "execution"
    EVALUATION = "evaluation"
    SUMMARIZATION = "summarization"


@dataclass
class LLMResponse:
    """Standardized response from any LLM provider."""
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class BaseLLM(ABC):
    """Abstract base class for LLM providers."""

    def __init__(self, model_name: str = "default", purpose: Optional[LLMPurpose] = None):
        self.model_name = model_name
        self.purpose = purpose

    @abstractmethod
    async def generate(self, prompt: str, **kwargs) -> LLMResponse:
        """Generate a text response from the LLM."""
        ...

    @abstractmethod
    async def generate_json(self, prompt: str, schema: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        """Generate a JSON response from the LLM."""
        ...


# Registry of LLM providers
_llm_registry: Dict[str, type] = {}


def register_llm(name: str, cls: type):
    """Register an LLM provider class."""
    _llm_registry[name] = cls


def get_llm(provider: str = "mock", purpose: Optional[LLMPurpose] = None, **kwargs) -> BaseLLM:
    """Factory function to get an LLM instance by provider name."""
    if provider not in _llm_registry:
        raise ValueError(f"Unknown LLM provider: {provider}. Available: {list(_llm_registry.keys())}")
    return _llm_registry[provider](purpose=purpose, **kwargs)
