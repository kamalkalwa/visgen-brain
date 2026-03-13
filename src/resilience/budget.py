"""Execution budget enforcement — token, time, and cost limits."""
import time
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


class BudgetExceededError(Exception):
    """Raised when an execution budget is exceeded."""
    def __init__(self, reason: str, budget_type: str):
        self.reason = reason
        self.budget_type = budget_type
        super().__init__(reason)


@dataclass
class ExecutionBudget:
    """Track and enforce resource budgets for graph execution.

    Usage:
        budget = ExecutionBudget(max_total_tokens=500_000, max_wall_time=600)
        budget.start()

        # After each operation:
        budget.record_tokens(1500, 500)
        budget.record_cost(0.003)
        budget.check()  # Raises BudgetExceededError if over limit
    """
    # Limits
    max_total_tokens: int = 500_000
    max_input_tokens: int = 400_000
    max_output_tokens: int = 100_000
    max_wall_time: float = 600.0         # seconds (10 minutes)
    max_cost: float = 5.00               # dollars
    max_retries_per_node: int = 3
    max_total_retries: int = 15
    max_nodes: int = 100

    # Tracking
    input_tokens_used: int = field(default=0, repr=False)
    output_tokens_used: int = field(default=0, repr=False)
    cost_accumulated: float = field(default=0.0, repr=False)
    retries_used: int = field(default=0, repr=False)
    nodes_executed: int = field(default=0, repr=False)
    start_time: float = field(default=0.0, repr=False)

    def start(self):
        """Mark the start of execution."""
        self.start_time = time.time()

    @property
    def total_tokens_used(self) -> int:
        return self.input_tokens_used + self.output_tokens_used

    @property
    def elapsed_seconds(self) -> float:
        if self.start_time == 0:
            return 0.0
        return time.time() - self.start_time

    def record_tokens(self, input_tokens: int, output_tokens: int):
        """Record token usage from an LLM call."""
        self.input_tokens_used += input_tokens
        self.output_tokens_used += output_tokens

    def record_cost(self, cost: float):
        """Record cost from an LLM call."""
        self.cost_accumulated += cost

    def record_retry(self):
        """Record a retry attempt."""
        self.retries_used += 1

    def record_node(self):
        """Record a node execution."""
        self.nodes_executed += 1

    def check(self) -> Optional[str]:
        """Check all budgets. Returns reason string if exceeded, None if OK.

        Does NOT raise — use check_or_raise() for that.
        """
        if self.total_tokens_used >= self.max_total_tokens:
            return f"Token budget exceeded: {self.total_tokens_used:,}/{self.max_total_tokens:,}"

        if self.input_tokens_used >= self.max_input_tokens:
            return f"Input token budget exceeded: {self.input_tokens_used:,}/{self.max_input_tokens:,}"

        if self.output_tokens_used >= self.max_output_tokens:
            return f"Output token budget exceeded: {self.output_tokens_used:,}/{self.max_output_tokens:,}"

        elapsed = self.elapsed_seconds
        if elapsed >= self.max_wall_time:
            return f"Time budget exceeded: {elapsed:.0f}s/{self.max_wall_time:.0f}s"

        if self.cost_accumulated >= self.max_cost:
            return f"Cost budget exceeded: ${self.cost_accumulated:.4f}/${self.max_cost:.2f}"

        if self.retries_used >= self.max_total_retries:
            return f"Retry budget exceeded: {self.retries_used}/{self.max_total_retries}"

        if self.nodes_executed >= self.max_nodes:
            return f"Node budget exceeded: {self.nodes_executed}/{self.max_nodes}"

        return None

    def check_or_raise(self):
        """Check budgets and raise BudgetExceededError if any exceeded."""
        reason = self.check()
        if reason:
            # Determine which budget type
            if "Token" in reason or "token" in reason:
                budget_type = "tokens"
            elif "Time" in reason or "time" in reason:
                budget_type = "time"
            elif "Cost" in reason or "cost" in reason:
                budget_type = "cost"
            elif "Retry" in reason or "retry" in reason:
                budget_type = "retries"
            else:
                budget_type = "unknown"
            raise BudgetExceededError(reason, budget_type)

    def get_usage(self) -> dict:
        """Get current usage summary."""
        return {
            "tokens": {
                "input": self.input_tokens_used,
                "output": self.output_tokens_used,
                "total": self.total_tokens_used,
                "limit": self.max_total_tokens,
                "pct": round(self.total_tokens_used / self.max_total_tokens * 100, 1) if self.max_total_tokens else 0,
            },
            "cost": {
                "accumulated": round(self.cost_accumulated, 4),
                "limit": self.max_cost,
                "pct": round(self.cost_accumulated / self.max_cost * 100, 1) if self.max_cost else 0,
            },
            "time": {
                "elapsed": round(self.elapsed_seconds, 1),
                "limit": self.max_wall_time,
                "pct": round(self.elapsed_seconds / self.max_wall_time * 100, 1) if self.max_wall_time else 0,
            },
            "retries": {
                "used": self.retries_used,
                "limit": self.max_total_retries,
            },
            "nodes": {
                "executed": self.nodes_executed,
                "limit": self.max_nodes,
            },
        }

    def remaining_token_budget(self) -> int:
        """Tokens remaining before budget exhaustion."""
        return max(0, self.max_total_tokens - self.total_tokens_used)

    def remaining_time(self) -> float:
        """Seconds remaining before time budget exhaustion."""
        return max(0.0, self.max_wall_time - self.elapsed_seconds)
