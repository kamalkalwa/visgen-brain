"""Execution budget tracking and enforcement."""

import time
from dataclasses import dataclass, field
from typing import Optional


class BudgetExceededError(Exception):
    """Raised when an execution budget limit is exceeded."""
    def __init__(self, budget_type: str, current: float, limit: float):
        self.budget_type = budget_type
        self.current = current
        self.limit = limit
        super().__init__(f"{budget_type} budget exceeded: {current} / {limit}")


@dataclass
class ExecutionBudget:
    """
    Tracks and enforces execution budgets for agent operations.

    Budgets:
    - max_tokens: Maximum total tokens (input + output)
    - max_time_seconds: Maximum wall-clock time
    - max_cost_usd: Maximum cost in USD
    - max_retries: Maximum retry attempts
    - max_nodes: Maximum neuron graph nodes
    """
    max_tokens: Optional[int] = None
    max_time_seconds: Optional[float] = None
    max_cost_usd: Optional[float] = None
    max_retries: Optional[int] = None
    max_nodes: Optional[int] = None

    # Tracked values
    tokens_used: int = 0
    cost_usd: float = 0.0
    retries_used: int = 0
    nodes_used: int = 0
    _start_time: Optional[float] = field(default=None, repr=False)

    def start(self):
        """Start the budget timer."""
        self._start_time = time.monotonic()

    @property
    def elapsed_seconds(self) -> float:
        """Get elapsed time since budget started."""
        if self._start_time is None:
            return 0.0
        return time.monotonic() - self._start_time

    def add_tokens(self, count: int):
        """Add token usage and check budget."""
        self.tokens_used += count
        self._check_token_budget()

    def add_cost(self, amount: float):
        """Add cost and check budget."""
        self.cost_usd += amount
        self._check_cost_budget()

    def add_retry(self):
        """Record a retry and check budget."""
        self.retries_used += 1
        self._check_retry_budget()

    def add_node(self):
        """Record a node creation and check budget."""
        self.nodes_used += 1
        self._check_node_budget()

    def check_all(self):
        """Check all budget constraints. Raises BudgetExceededError if any exceeded."""
        self._check_token_budget()
        self._check_time_budget()
        self._check_cost_budget()
        self._check_retry_budget()
        self._check_node_budget()

    def _check_token_budget(self):
        if self.max_tokens is not None and self.tokens_used > self.max_tokens:
            raise BudgetExceededError("token", self.tokens_used, self.max_tokens)

    def _check_time_budget(self):
        if self.max_time_seconds is not None and self.elapsed_seconds > self.max_time_seconds:
            raise BudgetExceededError("time", self.elapsed_seconds, self.max_time_seconds)

    def _check_cost_budget(self):
        if self.max_cost_usd is not None and self.cost_usd > self.max_cost_usd:
            raise BudgetExceededError("cost", self.cost_usd, self.max_cost_usd)

    def _check_retry_budget(self):
        if self.max_retries is not None and self.retries_used > self.max_retries:
            raise BudgetExceededError("retry", self.retries_used, self.max_retries)

    def _check_node_budget(self):
        if self.max_nodes is not None and self.nodes_used > self.max_nodes:
            raise BudgetExceededError("node", self.nodes_used, self.max_nodes)

    @property
    def remaining_tokens(self) -> Optional[int]:
        if self.max_tokens is None:
            return None
        return max(0, self.max_tokens - self.tokens_used)

    @property
    def remaining_time(self) -> Optional[float]:
        if self.max_time_seconds is None:
            return None
        return max(0, self.max_time_seconds - self.elapsed_seconds)

    def summary(self) -> dict:
        """Return a summary of budget usage."""
        return {
            "tokens": {"used": self.tokens_used, "limit": self.max_tokens},
            "time": {"elapsed": round(self.elapsed_seconds, 2), "limit": self.max_time_seconds},
            "cost": {"used": round(self.cost_usd, 6), "limit": self.max_cost_usd},
            "retries": {"used": self.retries_used, "limit": self.max_retries},
            "nodes": {"used": self.nodes_used, "limit": self.max_nodes},
        }
