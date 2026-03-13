"""Cost tracking for LLM usage across tasks."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


# Cost per 1M tokens (input, output) in USD
MODEL_PRICING = {
    "gpt-4": (30.0, 60.0),
    "gpt-4-turbo": (10.0, 30.0),
    "gpt-3.5-turbo": (0.5, 1.5),
    "claude-3-opus": (15.0, 75.0),
    "claude-3-sonnet": (3.0, 15.0),
    "claude-3-haiku": (0.25, 1.25),
    "claude-3.5-sonnet": (3.0, 15.0),
    "gemini-pro": (0.5, 1.5),
    "gemini-1.5-pro": (3.5, 10.5),
}

DEFAULT_PRICING = (1.0, 2.0)  # Fallback for unknown models


@dataclass
class TaskUsage:
    """Usage record for a single task."""
    task_id: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict = field(default_factory=dict)


class CostTracker:
    """
    Tracks LLM costs across tasks and models.

    Features:
    - Records per-call usage
    - Calculates cost per model using pricing table
    - Aggregates across tasks
    - Handles unknown models with default pricing
    """

    def __init__(self, pricing: Optional[Dict[str, tuple]] = None):
        self._pricing = pricing or dict(MODEL_PRICING)
        self._usage: List[TaskUsage] = []
        self._total_cost: float = 0.0

    def record_usage(self, task_id: str, model: str,
                     input_tokens: int, output_tokens: int,
                     metadata: Optional[Dict] = None) -> TaskUsage:
        """Record a usage event and calculate cost."""
        cost = self._calculate_cost(model, input_tokens, output_tokens)
        usage = TaskUsage(
            task_id=task_id,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            metadata=metadata or {},
        )
        self._usage.append(usage)
        self._total_cost += cost
        return usage

    def _calculate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """Calculate cost for a given model and token counts."""
        input_price, output_price = self._pricing.get(model, DEFAULT_PRICING)
        cost = (input_tokens * input_price + output_tokens * output_price) / 1_000_000
        return cost

    def get_total_cost(self) -> float:
        """Get total cost across all usage."""
        return self._total_cost

    def get_cost_by_model(self) -> Dict[str, float]:
        """Get cost breakdown by model."""
        costs: Dict[str, float] = {}
        for usage in self._usage:
            costs[usage.model] = costs.get(usage.model, 0.0) + usage.cost_usd
        return costs

    def get_cost_by_task(self) -> Dict[str, float]:
        """Get cost breakdown by task."""
        costs: Dict[str, float] = {}
        for usage in self._usage:
            costs[usage.task_id] = costs.get(usage.task_id, 0.0) + usage.cost_usd
        return costs

    def get_token_totals(self) -> Dict[str, int]:
        """Get total token counts."""
        input_total = sum(u.input_tokens for u in self._usage)
        output_total = sum(u.output_tokens for u in self._usage)
        return {
            "input_tokens": input_total,
            "output_tokens": output_total,
            "total_tokens": input_total + output_total,
        }

    def summary(self) -> Dict:
        """Get a full cost summary."""
        return {
            "total_cost_usd": round(self._total_cost, 6),
            "total_calls": len(self._usage),
            "cost_by_model": {k: round(v, 6) for k, v in self.get_cost_by_model().items()},
            "cost_by_task": {k: round(v, 6) for k, v in self.get_cost_by_task().items()},
            "tokens": self.get_token_totals(),
        }

    @property
    def usage_count(self) -> int:
        return len(self._usage)

    def clear(self):
        """Clear all usage records."""
        self._usage.clear()
        self._total_cost = 0.0
