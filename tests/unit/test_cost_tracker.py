"""Tests for CostTracker observability."""

import pytest
from src.observability.cost_tracker import CostTracker, TaskUsage, COST_PER_TOKEN


class TestCostTrackerRecording:
    """Test usage recording."""

    def test_records_usage_correctly(self, cost_tracker):
        cost = cost_tracker.record("task-1", "gpt-4o", 100, 50)
        assert isinstance(cost, float)
        assert cost > 0

    def test_records_multiple_usages(self, cost_tracker):
        cost_tracker.record("task-1", "gpt-4o", 100, 50)
        cost_tracker.record("task-2", "gpt-4o", 200, 100)
        summary = cost_tracker.get_summary()
        assert summary["total_calls"] == 2

    def test_record_returns_cost(self, cost_tracker):
        cost = cost_tracker.record("task-1", "gpt-4o", 100, 50)
        assert isinstance(cost, float)
        assert cost > 0


class TestCostCalculation:
    """Test cost calculation per model."""

    def test_gpt4o_cost_calculation(self, cost_tracker):
        # gpt-4o: $2.50/1M input, $10.0/1M output
        cost = cost_tracker.record("t1", "gpt-4o", 1_000_000, 1_000_000)
        expected = 2.50 + 10.0
        assert abs(cost - expected) < 0.01, (
            f"gpt-4o cost for 1M in + 1M out should be ${expected}, got ${cost}"
        )

    def test_claude_sonnet_cost(self, cost_tracker):
        # claude-sonnet-4-6: $3/1M input, $15/1M output
        cost = cost_tracker.record("t1", "claude-sonnet-4-6", 1000, 500)
        expected = 1000 * 3.0 / 1_000_000 + 500 * 15.0 / 1_000_000
        assert abs(cost - expected) < 0.0001

    def test_handles_unknown_model_with_zero_cost(self, cost_tracker):
        """Unknown models should have zero cost but tokens are still tracked."""
        cost = cost_tracker.record("t1", "unknown-model-xyz", 1000, 500)
        assert cost == 0.0, "Unknown model should have zero cost"
        usage = cost_tracker.get_task_usage("t1")
        assert usage is not None
        assert usage.total_input_tokens == 1000
        assert usage.total_output_tokens == 500


class TestCostAggregation:
    """Test cost aggregation across tasks and models."""

    def test_total_cost_aggregates(self, cost_tracker):
        cost_tracker.record("t1", "gpt-4o", 1000, 500)
        cost_tracker.record("t2", "gpt-4o", 2000, 1000)
        total = cost_tracker.get_total_cost()
        assert total > 0, "Total cost should be positive"

    def test_task_cost(self, cost_tracker):
        cost_tracker.record("task-a", "gpt-4o", 1000, 500)
        cost_tracker.record("task-b", "gpt-4o", 2000, 1000)
        cost_tracker.record("task-a", "claude-sonnet-4-6", 500, 250)

        cost_a = cost_tracker.get_task_cost("task-a")
        cost_b = cost_tracker.get_task_cost("task-b")
        assert cost_a > 0
        assert cost_b > 0

    def test_task_usage(self, cost_tracker):
        cost_tracker.record("t1", "gpt-4o", 100, 50)
        cost_tracker.record("t1", "gpt-4o", 200, 100)

        usage = cost_tracker.get_task_usage("t1")
        assert usage is not None
        assert usage.total_input_tokens == 300
        assert usage.total_output_tokens == 150

    def test_unknown_task_cost_is_zero(self, cost_tracker):
        assert cost_tracker.get_task_cost("nonexistent") == 0.0

    def test_unknown_task_usage_is_none(self, cost_tracker):
        assert cost_tracker.get_task_usage("nonexistent") is None


class TestCostSummary:
    """Test summary output."""

    def test_summary_structure(self, cost_tracker):
        cost_tracker.record("t1", "gpt-4o", 1000, 500)
        cost_tracker.record("t2", "claude-sonnet-4-6", 2000, 1000)

        summary = cost_tracker.get_summary()
        assert "total_cost_usd" in summary
        assert "total_input_tokens" in summary
        assert "total_output_tokens" in summary
        assert "total_calls" in summary
        assert "by_model" in summary
        assert "by_task" in summary
        assert summary["total_calls"] == 2

    def test_summary_includes_all_models(self, cost_tracker):
        models = ["gpt-4o", "claude-sonnet-4-6", "gemini-2.0-flash"]
        for model in models:
            cost_tracker.record("t1", model, 100, 50)

        summary = cost_tracker.get_summary()
        for model in models:
            assert model in summary["by_model"], f"Summary should include {model}"

    def test_summary_by_model_has_dict_entries(self, cost_tracker):
        cost_tracker.record("t1", "gpt-4o", 100, 50)
        summary = cost_tracker.get_summary()
        model_entry = summary["by_model"]["gpt-4o"]
        assert "input_tokens" in model_entry
        assert "output_tokens" in model_entry
        assert "cost_usd" in model_entry
        assert "call_count" in model_entry

    def test_summary_by_task(self, cost_tracker):
        cost_tracker.record("t1", "gpt-4o", 100, 50)
        cost_tracker.record("t2", "gpt-4o", 200, 100)
        summary = cost_tracker.get_summary()
        assert "t1" in summary["by_task"]
        assert "t2" in summary["by_task"]
        assert "total_cost_usd" in summary["by_task"]["t1"]

    def test_empty_tracker_summary(self, cost_tracker):
        summary = cost_tracker.get_summary()
        assert summary["total_cost_usd"] == 0
        assert summary["total_calls"] == 0
