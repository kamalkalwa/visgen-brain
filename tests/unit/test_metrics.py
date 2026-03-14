"""Tests for MetricsCollector observability."""

import time
import pytest
from src.observability.metrics import MetricsCollector, TaskMetrics


class TestTaskLifecycle:
    """Test start/end task lifecycle."""

    def test_start_task_creates_metrics(self, metrics_collector):
        result = metrics_collector.start_task("task-1")
        assert result is None  # start_task returns None
        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics is not None
        assert metrics["task_id"] == "task-1"

    def test_end_task_marks_success(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.end_task("task-1", success=True)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["success"] is True
        assert metrics["wall_time_seconds"] > 0

    def test_end_task_with_failure(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.end_task("task-1", success=False)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["success"] is False

    def test_end_unknown_task_does_not_raise(self, metrics_collector):
        # end_task silently returns for unknown tasks
        metrics_collector.end_task("nonexistent", success=False)

    def test_wall_time_calculated(self, metrics_collector):
        metrics_collector.start_task("task-1")
        time.sleep(0.05)
        metrics_collector.end_task("task-1", success=True)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["wall_time_seconds"] > 0


class TestRecordingMetrics:
    """Test recording nodes, tool calls, retries."""

    def test_record_nodes_completed(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_node("task-1", "node-1", "completed")
        metrics_collector.record_node("task-1", "node-2", "completed")
        metrics_collector.record_node("task-1", "node-3", "completed")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["nodes_executed"] == 3

    def test_record_nodes_failed(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_node("task-1", "node-1", "completed")
        metrics_collector.record_node("task-1", "node-2", "failed")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["nodes_executed"] == 1
        assert metrics["nodes_failed"] == 1

    def test_record_node_with_tokens_and_cost(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_node("task-1", "node-1", "completed", tokens=100, cost=0.05)
        metrics_collector.record_node("task-1", "node-2", "completed", tokens=200, cost=0.10)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["total_tokens"] == 300
        assert abs(metrics["total_cost_usd"] - 0.15) < 0.001

    def test_record_tool_calls(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_tool_call("task-1", "web_search")
        metrics_collector.record_tool_call("task-1", "file_read")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert "web_search" in metrics["tools_called"]
        assert "file_read" in metrics["tools_called"]

    def test_record_retries(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_retry("task-1")
        metrics_collector.record_retry("task-1")

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["retries"] == 2

    def test_record_ignores_unknown_task(self, metrics_collector):
        """Recording for unknown task should silently do nothing."""
        metrics_collector.record_node("nonexistent", "node-1", "completed")
        metrics_collector.record_tool_call("nonexistent", "web_search")
        metrics_collector.record_retry("nonexistent")
        # Should not raise


class TestGetTaskMetrics:
    """Test retrieving task metrics."""

    def test_get_existing_task_metrics(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics is not None
        assert metrics["task_id"] == "task-1"

    def test_get_nonexistent_returns_none(self, metrics_collector):
        metrics = metrics_collector.get_task_metrics("nonexistent")
        assert metrics is None

    def test_task_metrics_dict_structure(self, metrics_collector):
        metrics_collector.start_task("task-1")
        metrics_collector.record_node("task-1", "node-1", "completed", tokens=50)
        metrics_collector.record_node("task-1", "node-2", "completed", tokens=30)
        metrics_collector.record_tool_call("task-1", "web_search")
        metrics_collector.end_task("task-1", success=True)

        metrics = metrics_collector.get_task_metrics("task-1")
        assert metrics["task_id"] == "task-1"
        assert metrics["nodes_executed"] == 2
        assert metrics["total_tokens"] == 80
        assert "web_search" in metrics["tools_called"]
        assert metrics["success"] is True


class TestDashboard:
    """Test aggregate dashboard metrics."""

    def test_dashboard_with_tasks(self, metrics_collector):
        metrics_collector.start_task("t1")
        metrics_collector.record_node("t1", "n1", "completed")
        metrics_collector.record_node("t1", "n2", "completed")
        metrics_collector.record_node("t1", "n3", "completed")
        metrics_collector.record_tool_call("t1", "web_search")
        metrics_collector.record_tool_call("t1", "file_read")
        metrics_collector.end_task("t1", success=True)

        metrics_collector.start_task("t2")
        metrics_collector.record_node("t2", "n1", "completed")
        metrics_collector.record_retry("t2")
        metrics_collector.end_task("t2", success=False)

        dashboard = metrics_collector.get_dashboard()
        assert dashboard["total_tasks"] == 2
        assert dashboard["successful_tasks"] == 1
        assert dashboard["failed_tasks"] == 1
        assert dashboard["total_nodes_executed"] == 4
        assert dashboard["total_retries"] == 1

    def test_empty_dashboard(self, metrics_collector):
        dashboard = metrics_collector.get_dashboard()
        assert dashboard["total_tasks"] == 0
        assert dashboard["successful_tasks"] == 0
        assert dashboard["failed_tasks"] == 0
        assert dashboard["avg_wall_time_seconds"] == 0.0

    def test_dashboard_avg_wall_time(self, metrics_collector):
        metrics_collector.start_task("t1")
        time.sleep(0.05)
        metrics_collector.end_task("t1", success=True)

        dashboard = metrics_collector.get_dashboard()
        assert dashboard["avg_wall_time_seconds"] > 0

    def test_dashboard_has_per_task_data(self, metrics_collector):
        metrics_collector.start_task("t1")
        metrics_collector.end_task("t1", success=True)

        dashboard = metrics_collector.get_dashboard()
        assert "tasks" in dashboard
        assert "t1" in dashboard["tasks"]
