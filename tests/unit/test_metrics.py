"""Tests for MetricsCollector observability."""

import time
import pytest
from datetime import datetime
from src.observability.metrics import MetricsCollector, TaskMetrics


class TestTaskLifecycle:
    """Test start/end task lifecycle."""

    def test_start_task_creates_metrics(self, metrics_collector):
        metrics = metrics_collector.start_task("task-1")
        assert isinstance(metrics, TaskMetrics)
        assert metrics.task_id == "task-1"
        assert metrics.started_at is not None
        assert metrics.ended_at is None

    def test_end_task_sets_ended_at(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.end_task("task-1", success=True)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.ended_at is not None
        assert metrics.success is True

    def test_end_task_with_failure(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.end_task("task-1", success=False)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.success is False

    def test_end_unknown_task_raises(self, metrics_collector):
        with pytest.raises(KeyError):
            metrics_collector.end_task("nonexistent")

    def test_duration_calculated(self, metrics_collector):
        metrics_collector.start_task("task-1")
        time.sleep(0.05)
        metrics_collector.end_task("task-1")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.duration_seconds is not None
        assert metrics.duration_seconds > 0


class TestRecordingMetrics:
    """Test recording nodes, tool calls, retries."""

    def test_record_nodes(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_node("task-1", count=3)
        metrics_collector.record_node("task-1", count=2)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.nodes_created == 5

    def test_record_tool_calls(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_tool_call("task-1")
        metrics_collector.record_tool_call("task-1")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.tool_calls == 2

    def test_record_llm_calls(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_llm_call("task-1", count=5)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.llm_calls == 5

    def test_record_retries(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_retry("task-1")
        metrics_collector.record_retry("task-1")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.retries == 2

    def test_record_errors(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_error("task-1")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics.errors == 1

    def test_record_ignores_unknown_task(self, metrics_collector):
        """Recording for unknown task should silently do nothing."""
        metrics_collector.record_node("nonexistent")
        metrics_collector.record_tool_call("nonexistent")
        # Should not raise


class TestGetTaskMetrics:
    """Test retrieving task metrics."""

    def test_get_existing_task_metrics(self, metrics_collector):
        metrics_collector.start_task("task-1", metadata={"type": "search"})
        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics is not None
        assert metrics.metadata == {"type": "search"}

    def test_get_nonexistent_returns_none(self, metrics_collector):
        metrics = metrics_collector.get_task_metrics("nonexistent")
        assert metrics is None

    def test_task_metrics_to_dict(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_node("task-1", count=2)
        metrics_collector.record_tool_call("task-1")
        metrics_collector.end_task("task-1")

        metrics = metrics_collector.get_task_metrics("task-1")
        d = metrics.to_dict()
        assert d["task_id"] == "task-1"
        assert d["nodes_created"] == 2
        assert d["tool_calls"] == 1
        assert d["success"] is True


class TestDashboard:
    """Test aggregate dashboard metrics."""

    def test_dashboard_with_tasks(self, metrics_collector):
        metrics_collector.start_task("t1")
        metrics_collector.record_node("t1", count=3)
        metrics_collector.record_tool_call("t1", count=2)
        metrics_collector.end_task("t1", success=True)

        metrics_collector.start_task("t2")
        metrics_collector.record_node("t2", count=1)
        metrics_collector.record_retry("t2")
        metrics_collector.end_task("t2", success=False)

        dashboard = metrics_collector.get_dashboard()
        assert dashboard["total_tasks"] == 2
        assert dashboard["completed_tasks"] == 2
        assert dashboard["success_rate"] == 0.5
        assert dashboard["total_nodes"] == 4
        assert dashboard["total_tool_calls"] == 2
        assert dashboard["total_retries"] == 1

    def test_empty_dashboard(self, metrics_collector):
        dashboard = metrics_collector.get_dashboard()
        assert dashboard["total_tasks"] == 0
        assert dashboard["completed_tasks"] == 0
        assert dashboard["success_rate"] == 0.0
        assert dashboard["avg_duration_seconds"] == 0.0

    def test_dashboard_avg_duration(self, metrics_collector):
        metrics_collector.start_task("t1")
        time.sleep(0.05)
        metrics_collector.end_task("t1")

        dashboard = metrics_collector.get_dashboard()
        assert dashboard["avg_duration_seconds"] > 0

    def test_clear_resets_everything(self, metrics_collector):
        metrics_collector.start_task("t1")
        metrics_collector.end_task("t1")
        metrics_collector.clear()

        dashboard = metrics_collector.get_dashboard()
        assert dashboard["total_tasks"] == 0
