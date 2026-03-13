"""Tests for ExecutionBudget tracking and enforcement."""

import time
import pytest
from src.resilience.budget import ExecutionBudget, BudgetExceededError


class TestTokenBudget:
    """Test token budget enforcement."""

    def test_add_tokens_within_limit(self):
        budget = ExecutionBudget(max_tokens=100)
        budget.add_tokens(50)
        assert budget.tokens_used == 50

    def test_add_tokens_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_tokens=100)
        budget.add_tokens(50)
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.add_tokens(60)
        assert exc_info.value.budget_type == "token"
        assert exc_info.value.current == 110
        assert exc_info.value.limit == 100

    def test_remaining_tokens(self):
        budget = ExecutionBudget(max_tokens=100)
        budget.add_tokens(30)
        assert budget.remaining_tokens == 70

    def test_remaining_tokens_none_when_unlimited(self):
        budget = ExecutionBudget()
        assert budget.remaining_tokens is None

    def test_tokens_at_exact_limit_passes(self):
        budget = ExecutionBudget(max_tokens=100)
        budget.add_tokens(100)  # Should not raise
        assert budget.tokens_used == 100


class TestTimeBudget:
    """Test time budget enforcement."""

    def test_elapsed_time_tracking(self):
        budget = ExecutionBudget(max_time_seconds=10.0)
        budget.start()
        time.sleep(0.05)
        assert budget.elapsed_seconds > 0, "Elapsed time should be tracked after start()"

    def test_time_budget_exceeded_raises(self):
        budget = ExecutionBudget(max_time_seconds=0.01)
        budget.start()
        time.sleep(0.02)
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.check_all()
        assert exc_info.value.budget_type == "time"

    def test_elapsed_zero_before_start(self):
        budget = ExecutionBudget(max_time_seconds=10.0)
        assert budget.elapsed_seconds == 0.0

    def test_remaining_time(self):
        budget = ExecutionBudget(max_time_seconds=10.0)
        budget.start()
        remaining = budget.remaining_time
        assert remaining is not None
        assert remaining <= 10.0


class TestCostBudget:
    """Test cost budget enforcement."""

    def test_add_cost_within_limit(self):
        budget = ExecutionBudget(max_cost_usd=1.0)
        budget.add_cost(0.50)
        assert budget.cost_usd == 0.50

    def test_add_cost_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_cost_usd=1.0)
        budget.add_cost(0.60)
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.add_cost(0.50)
        assert exc_info.value.budget_type == "cost"


class TestRetryBudget:
    """Test retry count enforcement."""

    def test_add_retries_within_limit(self):
        budget = ExecutionBudget(max_retries=3)
        budget.add_retry()
        budget.add_retry()
        budget.add_retry()
        assert budget.retries_used == 3

    def test_add_retry_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_retries=2)
        budget.add_retry()
        budget.add_retry()
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.add_retry()
        assert exc_info.value.budget_type == "retry"


class TestNodeBudget:
    """Test node count enforcement."""

    def test_add_nodes_within_limit(self):
        budget = ExecutionBudget(max_nodes=5)
        for _ in range(5):
            budget.add_node()
        assert budget.nodes_used == 5

    def test_add_node_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_nodes=2)
        budget.add_node()
        budget.add_node()
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.add_node()
        assert exc_info.value.budget_type == "node"


class TestCombinedBudgets:
    """Test multiple budget constraints together."""

    def test_check_all_passes_when_all_within_limits(self, execution_budget):
        execution_budget.start()
        execution_budget.add_tokens(100)
        execution_budget.add_cost(0.01)
        execution_budget.add_retry()
        execution_budget.add_node()
        execution_budget.check_all()  # Should not raise

    def test_no_limits_set_never_raises(self):
        budget = ExecutionBudget()
        budget.add_tokens(999999)
        budget.add_cost(999999.0)
        budget.add_retry()
        budget.add_node()
        budget.check_all()  # Should not raise

    def test_summary_includes_all_fields(self, execution_budget):
        execution_budget.start()
        execution_budget.add_tokens(50)
        execution_budget.add_cost(0.05)
        summary = execution_budget.summary()

        assert "tokens" in summary
        assert "time" in summary
        assert "cost" in summary
        assert "retries" in summary
        assert "nodes" in summary
        assert summary["tokens"]["used"] == 50
        assert summary["tokens"]["limit"] == 1000
