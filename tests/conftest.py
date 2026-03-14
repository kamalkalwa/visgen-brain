"""Common test fixtures for the VisGen AI Brain test suite."""

import json
import pytest
from typing import Any, AsyncIterator, Dict, List, Optional

from src.llm.base import BaseLLM, LLMResponse
from src.llm.factory import LLMPurpose
from src.resilience.circuit_breaker import CircuitBreaker
from src.resilience.budget import ExecutionBudget
from src.resilience.loop_detector import LoopDetector
from src.memory.working_memory import WorkingMemory
from src.memory.episodic import EpisodicMemoryStore, Episode, EpisodeStep
from src.memory.semantic import SemanticMemoryStore
from src.guardrails.input_guard import InputGuardrail
from src.guardrails.output_guard import OutputGuardrail
from src.observability.cost_tracker import CostTracker
from src.observability.metrics import MetricsCollector


class MockLLM(BaseLLM):
    """Mock LLM for testing. Returns pre-configured responses in sequence."""

    def __init__(self, responses: Optional[List[str]] = None):
        super().__init__(model="mock")
        self.responses = iter(responses or ["mock response"])
        self.calls: List[Dict[str, Any]] = []

    async def generate(self, prompt: str, **kwargs) -> LLMResponse:
        self.calls.append({"prompt": prompt, **kwargs})
        text = next(self.responses, "default mock response")
        return LLMResponse(
            text=text,
            model="mock",
            input_tokens=10,
            output_tokens=20,
            finish_reason="stop",
        )

    async def generate_json(self, prompt: str, schema: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        response = await self.generate(prompt, **kwargs)
        return json.loads(response.text)

    async def generate_stream(self, prompt: str, **kwargs) -> AsyncIterator[str]:
        response = await self.generate(prompt, **kwargs)
        for word in response.text.split():
            yield word


@pytest.fixture
def mock_llm():
    """Provide a MockLLM with default responses."""
    return MockLLM(responses=["response 1", "response 2", "response 3"])


@pytest.fixture
def mock_llm_json():
    """Provide a MockLLM configured for JSON responses."""
    return MockLLM(responses=[
        '{"result": "success", "data": [1, 2, 3]}',
        '{"result": "done"}',
    ])


@pytest.fixture
def circuit_breaker():
    """Provide a CircuitBreaker with low thresholds for testing."""
    return CircuitBreaker("test", failure_threshold=3, reset_timeout=0.1)


@pytest.fixture
def execution_budget():
    """Provide an ExecutionBudget with conservative limits."""
    return ExecutionBudget(
        max_total_tokens=1000,
        max_wall_time=10.0,
        max_cost=1.0,
        max_total_retries=5,
        max_nodes=10,
    )


@pytest.fixture
def loop_detector():
    """Provide a LoopDetector with default settings."""
    return LoopDetector(window=20, repeat_threshold=3, max_cycle_length=5)


@pytest.fixture
def working_memory():
    """Provide a WorkingMemory with small limits for testing."""
    return WorkingMemory(max_context_tokens=500, max_recent_turns=10)


@pytest.fixture
def episodic_store():
    """Provide an EpisodicMemoryStore."""
    return EpisodicMemoryStore()


@pytest.fixture
def semantic_store():
    """Provide a SemanticMemoryStore."""
    return SemanticMemoryStore()


@pytest.fixture
def input_guardrail():
    """Provide an InputGuardrail with default settings."""
    return InputGuardrail(max_input_length=50000)


@pytest.fixture
def output_guardrail():
    """Provide an OutputGuardrail with known tools."""
    return OutputGuardrail(valid_tools={"web_search", "file_read", "code_execute", "calculator"})


@pytest.fixture
def cost_tracker():
    """Provide a CostTracker."""
    return CostTracker()


@pytest.fixture
def metrics_collector():
    """Provide a MetricsCollector."""
    return MetricsCollector()
