"""Tests for CostTracker observability."""

import pytest
from src.observability.cost_tracker import CostTracker, TaskUsage, MODEL_PRICING, DEFAULT_PRICING


class TestCostTrackerRecording:
    """Test usage recording."""

    def test_records_usage_correctly(self, cost_tracker):
        usage = cost_tracker.record_usage("task-1", "gpt-4", 100, 50)
        assert isinstance(usage, TaskUsage)
        assert usage.task_id == "task-1"
        assert usage.model == "gpt-4"
        assert usage.input_tokens == 100
        assert usage.output_tokens == 50
        assert usage.cost_usd > 0

    def test_records_multiple_usages(self, cost_tracker):
        cost_tracker.record_usage("task-1", "gpt-4", 100, 50)
        cost_tracker.record_usage("task-2", "gpt-4", 200, 100)
        assert cost_tracker.usage_count == 2

    def test_usage_has_timestamp(self, cost_tracker):
        usage = cost_tracker.record_usage("task-1", "gpt-4", 100, 50)
        assert usage.timestamp is not None


class TestCostCalculation:
    """Test cost calculation per model."""

    def test_gpt4_cost_calculation(self, cost_tracker):
        # GPT-4: $30/1M input, $60/1M output
        usage = cost_tracker.record_usage("t1", "gpt-4", 1_000_000, 1_000_000)
        expected = 30.0 + 60.0
        assert abs(usage.cost_usd - expected) < 0.01, (
            f"GPT-4 cost for 1M in + 1M out should be ${expected}, got ${usage.cost_usd}"
        )

    def test_claude_sonnet_cost(self, cost_tracker):
        # Claude 3.5 Sonnet: $3/1M input, $15/1M output
        usage = cost_tracker.record_usage("t1", "claude-3.5-sonnet", 1000, 500)
        expected = (1000 * 3.0 + 500 * 15.0) / 1_000_000
        assert abs(usage.cost_usd - expected) < 0.0001

    def test_handles_unknown_model_with_default_pricing(self, cost_tracker):
        """Unknown models should use default pricing without errors."""
        usage = cost_tracker.record_usage("t1", "unknown-model-xyz", 1000, 500)
        expected = (1000 * DEFAULT_PRICING[0] + 500 * DEFAULT_PRICING[1]) / 1_000_000
        assert abs(usage.cost_usd - expected) < 0.0001, "Unknown model should use default pricing"


class TestCostAggregation:
    """Test cost aggregation across tasks and models."""

    def test_total_cost_aggregates(self, cost_tracker):
        cost_tracker.record_usage("t1", "gpt-4", 1000, 500)
        cost_tracker.record_usage("t2", "gpt-4", 2000, 1000)
        total = cost_tracker.get_total_cost()
        assert total > 0, "Total cost should be positive"

    def test_cost_by_model(self, cost_tracker):
        cost_tracker.record_usage("t1", "gpt-4", 1000, 500)
        cost_tracker.record_usage("t2", "claude-3.5-sonnet", 1000, 500)
        cost_tracker.record_usage("t3", "gpt-4", 500, 250)

        by_model = cost_tracker.get_cost_by_model()
        assert "gpt-4" in by_model
        assert "claude-3.5-sonnet" in by_model
        assert len(by_model) == 2

    def test_cost_by_task(self, cost_tracker):
        cost_tracker.record_usage("task-a", "gpt-4", 1000, 500)
        cost_tracker.record_usage("task-b", "gpt-4", 2000, 1000)
        cost_tracker.record_usage("task-a", "claude-3.5-sonnet", 500, 250)

        by_task = cost_tracker.get_cost_by_task()
        assert "task-a" in by_task
        assert "task-b" in by_task
        assert by_task["task-a"] > by_task["task-b"], (
            "task-a has more calls so should cost more"
        )

    def test_token_totals(self, cost_tracker):
        cost_tracker.record_usage("t1", "gpt-4", 100, 50)
        cost_tracker.record_usage("t2", "gpt-4", 200, 100)

        totals = cost_tracker.get_token_totals()
        assert totals["input_tokens"] == 300
        assert totals["output_tokens"] == 150
        assert totals["total_tokens"] == 450


class TestCostSummary:
    """Test summary output."""

    def test_summary_structure(self, cost_tracker):
        cost_tracker.record_usage("t1", "gpt-4", 1000, 500)
        cost_tracker.record_usage("t2", "claude-3.5-sonnet", 2000, 1000)

        summary = cost_tracker.summary()
        assert "total_cost_usd" in summary
        assert "total_calls" in summary
        assert "cost_by_model" in summary
        assert "cost_by_task" in summary
        assert "tokens" in summary
        assert summary["total_calls"] == 2

    def test_summary_includes_all_models(self, cost_tracker):
        models = ["gpt-4", "claude-3.5-sonnet", "gemini-pro"]
        for model in models:
            cost_tracker.record_usage("t1", model, 100, 50)

        summary = cost_tracker.summary()
        for model in models:
            assert model in summary["cost_by_model"], f"Summary should include {model}"

    def test_empty_tracker_summary(self, cost_tracker):
        summary = cost_tracker.summary()
        assert summary["total_cost_usd"] == 0
        assert summary["total_calls"] == 0

    def test_clear_resets_all(self, cost_tracker):
        cost_tracker.record_usage("t1", "gpt-4", 1000, 500)
        cost_tracker.clear()
        assert cost_tracker.usage_count == 0
        assert cost_tracker.get_total_cost() == 0.0
