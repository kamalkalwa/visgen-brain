"""Common test fixtures for the VisGen AI Brain test suite."""

import json
import pytest
from typing import Any, Dict, List, Optional

from src.llm.base import BaseLLM, LLMResponse, LLMPurpose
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

    def __init__(self, responses: Optional[List[str]] = None, purpose: Optional[LLMPurpose] = None):
        super().__init__(model_name="mock", purpose=purpose)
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
        )

    async def generate_json(self, prompt: str, schema: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        response = await self.generate(prompt, **kwargs)
        return json.loads(response.text)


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
    return CircuitBreaker(failure_threshold=3, reset_timeout=0.1, name="test")


@pytest.fixture
def execution_budget():
    """Provide an ExecutionBudget with conservative limits."""
    return ExecutionBudget(
        max_tokens=1000,
        max_time_seconds=10.0,
        max_cost_usd=1.0,
        max_retries=5,
        max_nodes=10,
    )


@pytest.fixture
def loop_detector():
    """Provide a LoopDetector with default settings."""
    return LoopDetector(window_size=20, repeat_threshold=3, cycle_max_length=5)


@pytest.fixture
def working_memory():
    """Provide a WorkingMemory with small limits for testing."""
    return WorkingMemory(max_messages=10, max_tokens_estimate=500)


@pytest.fixture
def episodic_store():
    """Provide an EpisodicMemoryStore."""
    return EpisodicMemoryStore(max_episodes=50)


@pytest.fixture
def semantic_store():
    """Provide a SemanticMemoryStore."""
    return SemanticMemoryStore()


@pytest.fixture
def input_guardrail():
    """Provide an InputGuardrail with all checks enabled."""
    return InputGuardrail(check_injection=True, check_pii=True)


@pytest.fixture
def output_guardrail():
    """Provide an OutputGuardrail with known tools."""
    return OutputGuardrail(known_tools={"web_search", "file_read", "code_execute", "calculator"})


@pytest.fixture
def cost_tracker():
    """Provide a CostTracker."""
    return CostTracker()


@pytest.fixture
def metrics_collector():
    """Provide a MetricsCollector."""
    return MetricsCollector()
