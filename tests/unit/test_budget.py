"""Tests for ExecutionBudget tracking and enforcement."""

import time
import pytest
from src.resilience.budget import ExecutionBudget, BudgetExceededError


class TestTokenBudget:
    """Test token budget enforcement."""

    def test_record_tokens_within_limit(self):
        budget = ExecutionBudget(max_total_tokens=100)
        budget.record_tokens(30, 20)
        assert budget.total_tokens_used == 50

    def test_record_tokens_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_total_tokens=100)
        budget.record_tokens(60, 50)
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.check_or_raise()
        assert exc_info.value.budget_type == "tokens"

    def test_remaining_token_budget(self):
        budget = ExecutionBudget(max_total_tokens=100)
        budget.record_tokens(20, 10)
        assert budget.remaining_token_budget() == 70

    def test_tokens_at_exact_limit_raises(self):
        budget = ExecutionBudget(max_total_tokens=100)
        budget.record_tokens(50, 50)
        # At exact limit, check() returns a reason (>= comparison)
        reason = budget.check()
        assert reason is not None

    def test_check_returns_none_within_limits(self):
        budget = ExecutionBudget(max_total_tokens=100)
        budget.record_tokens(10, 10)
        assert budget.check() is None


class TestTimeBudget:
    """Test time budget enforcement."""

    def test_elapsed_time_tracking(self):
        budget = ExecutionBudget(max_wall_time=10.0)
        budget.start()
        time.sleep(0.05)
        assert budget.elapsed_seconds > 0, "Elapsed time should be tracked after start()"

    def test_time_budget_exceeded_raises(self):
        budget = ExecutionBudget(max_wall_time=0.01)
        budget.start()
        time.sleep(0.02)
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.check_or_raise()
        assert exc_info.value.budget_type == "time"

    def test_elapsed_zero_before_start(self):
        budget = ExecutionBudget(max_wall_time=10.0)
        assert budget.elapsed_seconds == 0.0

    def test_remaining_time(self):
        budget = ExecutionBudget(max_wall_time=10.0)
        budget.start()
        remaining = budget.remaining_time()
        assert remaining is not None
        assert remaining <= 10.0


class TestCostBudget:
    """Test cost budget enforcement."""

    def test_record_cost_within_limit(self):
        budget = ExecutionBudget(max_cost=1.0)
        budget.record_cost(0.50)
        assert budget.cost_accumulated == 0.50

    def test_record_cost_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_cost=1.0)
        budget.record_cost(0.60)
        budget.record_cost(0.50)
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.check_or_raise()
        assert exc_info.value.budget_type == "cost"


class TestRetryBudget:
    """Test retry count enforcement."""

    def test_record_retries_within_limit(self):
        budget = ExecutionBudget(max_total_retries=3)
        budget.record_retry()
        budget.record_retry()
        budget.record_retry()
        assert budget.retries_used == 3

    def test_record_retry_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_total_retries=2)
        budget.record_retry()
        budget.record_retry()
        # At exact limit (>=), check detects exceeded
        with pytest.raises(BudgetExceededError) as exc_info:
            budget.check_or_raise()
        assert exc_info.value.budget_type == "retries"


class TestNodeBudget:
    """Test node count enforcement."""

    def test_record_nodes_within_limit(self):
        budget = ExecutionBudget(max_nodes=5)
        for _ in range(4):
            budget.record_node()
        assert budget.nodes_executed == 4

    def test_record_node_exceeds_limit_raises(self):
        budget = ExecutionBudget(max_nodes=2)
        budget.record_node()
        budget.record_node()
        reason = budget.check()
        assert reason is not None
        assert "Node" in reason or "node" in reason


class TestCombinedBudgets:
    """Test multiple budget constraints together."""

    def test_check_passes_when_all_within_limits(self, execution_budget):
        execution_budget.start()
        execution_budget.record_tokens(50, 50)
        execution_budget.record_cost(0.01)
        execution_budget.record_retry()
        execution_budget.record_node()
        assert execution_budget.check() is None  # Should not return a reason

    def test_default_budget_allows_usage(self):
        budget = ExecutionBudget()
        budget.record_tokens(1000, 500)
        budget.record_cost(0.10)
        budget.record_retry()
        budget.record_node()
        assert budget.check() is None  # Should not return a reason

    def test_get_usage_includes_all_fields(self, execution_budget):
        execution_budget.start()
        execution_budget.record_tokens(30, 20)
        execution_budget.record_cost(0.05)
        usage = execution_budget.get_usage()

        assert "tokens" in usage
        assert "time" in usage
        assert "cost" in usage
        assert "retries" in usage
        assert "nodes" in usage
        assert usage["tokens"]["total"] == 50
        assert usage["tokens"]["limit"] == 1000
