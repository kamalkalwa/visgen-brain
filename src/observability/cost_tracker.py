from __future__ import annotations

import threading
from typing import Any

from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Cost table — USD per token
# ---------------------------------------------------------------------------

COST_PER_TOKEN: dict[str, dict[str, float]] = {
    "gemini-2.0-flash": {
        "input": 0.075 / 1_000_000,
        "output": 0.30 / 1_000_000,
    },
    "gemini-2.5-pro": {
        "input": 1.25 / 1_000_000,
        "output": 10.0 / 1_000_000,
    },
    "gpt-4o": {
        "input": 2.50 / 1_000_000,
        "output": 10.0 / 1_000_000,
    },
    "gpt-4o-mini": {
        "input": 0.15 / 1_000_000,
        "output": 0.60 / 1_000_000,
    },
    "claude-sonnet-4-6": {
        "input": 3.0 / 1_000_000,
        "output": 15.0 / 1_000_000,
    },
    "claude-haiku-4-5": {
        "input": 0.80 / 1_000_000,
        "output": 4.0 / 1_000_000,
    },
}


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


class ModelUsage(BaseModel):
    """Per-model breakdown of token usage and cost."""

    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    call_count: int = 0


class TaskUsage(BaseModel):
    """Aggregated token usage and cost for a single task (or the global total)."""

    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    call_count: int = 0
    by_model: dict = {}  # model name -> ModelUsage

    def _record(self, model: str, input_tokens: int, output_tokens: int, cost: float) -> None:
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost_usd += cost
        self.call_count += 1

        if model not in self.by_model:
            self.by_model[model] = ModelUsage()

        entry = self.by_model[model]
        entry.input_tokens += input_tokens
        entry.output_tokens += output_tokens
        entry.cost_usd += cost
        entry.call_count += 1


# ---------------------------------------------------------------------------
# Cost tracker
# ---------------------------------------------------------------------------


class CostTracker:
    """Thread-safe tracker for token usage and costs across LLM calls."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._usage: dict[str, TaskUsage] = {}
        self._total = TaskUsage()

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------

    def record(
        self,
        task_id: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Record token usage for a task and return the cost of this call.

        If *model* is not present in :data:`COST_PER_TOKEN` the cost is
        assumed to be zero but the tokens are still tracked.
        """
        rates = COST_PER_TOKEN.get(model, {"input": 0.0, "output": 0.0})
        cost = input_tokens * rates["input"] + output_tokens * rates["output"]

        with self._lock:
            if task_id not in self._usage:
                self._usage[task_id] = TaskUsage()

            self._usage[task_id]._record(model, input_tokens, output_tokens, cost)
            self._total._record(model, input_tokens, output_tokens, cost)

        return cost

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_task_cost(self, task_id: str) -> float:
        """Return total USD cost for *task_id*, or 0.0 if unknown."""
        with self._lock:
            usage = self._usage.get(task_id)
            return usage.total_cost_usd if usage else 0.0

    def get_task_usage(self, task_id: str) -> TaskUsage | None:
        """Return a snapshot of usage for *task_id*."""
        with self._lock:
            usage = self._usage.get(task_id)
            return usage.copy(deep=True) if usage else None

    def get_total_cost(self) -> float:
        """Return the aggregate USD cost across all tasks."""
        with self._lock:
            return self._total.total_cost_usd

    def get_summary(self) -> dict[str, Any]:
        """Return a JSON-serialisable summary of all usage."""
        with self._lock:
            return {
                "total_cost_usd": self._total.total_cost_usd,
                "total_input_tokens": self._total.total_input_tokens,
                "total_output_tokens": self._total.total_output_tokens,
                "total_calls": self._total.call_count,
                "by_model": {
                    model: entry.dict()
                    for model, entry in self._total.by_model.items()
                },
                "by_task": {
                    tid: {
                        "total_cost_usd": u.total_cost_usd,
                        "total_input_tokens": u.total_input_tokens,
                        "total_output_tokens": u.total_output_tokens,
                        "call_count": u.call_count,
                    }
                    for tid, u in self._usage.items()
                },
            }
