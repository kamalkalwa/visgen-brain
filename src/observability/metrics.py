from __future__ import annotations

import threading
import time
from typing import Any

from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


class TaskMetrics(BaseModel):
    """Metrics collected for a single task execution."""

    task_id: str = ""
    start_time: float = 0.0
    end_time: float = 0.0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    nodes_executed: int = 0
    nodes_failed: int = 0
    retries: int = 0
    tools_called: list = []
    success: bool = False

    @property
    def wall_time_seconds(self) -> float:
        if self.end_time and self.start_time:
            return self.end_time - self.start_time
        return 0.0


# ---------------------------------------------------------------------------
# Metrics collector
# ---------------------------------------------------------------------------


class MetricsCollector:
    """Collect and expose operational metrics for tasks and their nodes.

    All public methods are thread-safe.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._task_metrics: dict[str, TaskMetrics] = {}

    # ------------------------------------------------------------------
    # Task lifecycle
    # ------------------------------------------------------------------

    def start_task(self, task_id: str) -> None:
        """Begin tracking a task."""
        with self._lock:
            self._task_metrics[task_id] = TaskMetrics(
                task_id=task_id,
                start_time=time.time(),
            )

    def end_task(self, task_id: str, success: bool) -> None:
        """Mark a task as complete."""
        with self._lock:
            metrics = self._task_metrics.get(task_id)
            if metrics is None:
                return
            metrics.end_time = time.time()
            metrics.success = success

    # ------------------------------------------------------------------
    # Recording events
    # ------------------------------------------------------------------

    def record_node(
        self,
        task_id: str,
        node_id: str,
        status: str,
        tokens: int = 0,
        cost: float = 0.0,
    ) -> None:
        """Record node completion within a task.

        Args:
            task_id: The parent task identifier.
            node_id: The node identifier (recorded for diagnostics).
            status: ``"completed"`` or ``"failed"``.
            tokens: Total tokens consumed by the node.
            cost: USD cost of the node execution.
        """
        with self._lock:
            metrics = self._task_metrics.get(task_id)
            if metrics is None:
                return
            if status == "completed":
                metrics.nodes_executed += 1
            elif status == "failed":
                metrics.nodes_failed += 1
            else:
                metrics.nodes_executed += 1
            metrics.total_tokens += tokens
            metrics.total_cost_usd += cost

    def record_tool_call(self, task_id: str, tool_name: str) -> None:
        """Record a tool invocation within a task."""
        with self._lock:
            metrics = self._task_metrics.get(task_id)
            if metrics is None:
                return
            if tool_name not in metrics.tools_called:
                metrics.tools_called.append(tool_name)

    def record_retry(self, task_id: str) -> None:
        """Record a retry event for a task."""
        with self._lock:
            metrics = self._task_metrics.get(task_id)
            if metrics is None:
                return
            metrics.retries += 1

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_task_metrics(self, task_id: str) -> dict[str, Any] | None:
        """Return a JSON-serialisable dict of metrics for *task_id*.

        Returns ``None`` if the task has not been tracked.

        Example return value::

            {
                "task_id": "abc-123",
                "total_tokens": 45230,
                "total_cost_usd": 0.034,
                "wall_time_seconds": 23.4,
                "nodes_executed": 7,
                "nodes_failed": 1,
                "retries": 2,
                "tools_called": ["browser.navigate", "file.write"],
                "success": true,
            }
        """
        with self._lock:
            metrics = self._task_metrics.get(task_id)
            if metrics is None:
                return None
            return {
                "task_id": metrics.task_id,
                "total_tokens": metrics.total_tokens,
                "total_cost_usd": metrics.total_cost_usd,
                "wall_time_seconds": metrics.wall_time_seconds,
                "nodes_executed": metrics.nodes_executed,
                "nodes_failed": metrics.nodes_failed,
                "retries": metrics.retries,
                "tools_called": list(metrics.tools_called),
                "success": metrics.success,
            }

    def get_dashboard(self) -> dict[str, Any]:
        """Return aggregate dashboard metrics across all tracked tasks.

        Example return value::

            {
                "total_tasks": 12,
                "successful_tasks": 10,
                "failed_tasks": 2,
                "total_tokens": 320400,
                "total_cost_usd": 1.27,
                "total_nodes_executed": 84,
                "total_nodes_failed": 3,
                "total_retries": 5,
                "avg_wall_time_seconds": 18.3,
                "tasks": { ... per-task summaries ... },
            }
        """
        with self._lock:
            total_tasks = len(self._task_metrics)
            successful = sum(1 for m in self._task_metrics.values() if m.success)
            failed = sum(
                1
                for m in self._task_metrics.values()
                if m.end_time > 0 and not m.success
            )
            total_tokens = sum(m.total_tokens for m in self._task_metrics.values())
            total_cost = sum(m.total_cost_usd for m in self._task_metrics.values())
            total_nodes_exec = sum(
                m.nodes_executed for m in self._task_metrics.values()
            )
            total_nodes_fail = sum(
                m.nodes_failed for m in self._task_metrics.values()
            )
            total_retries = sum(m.retries for m in self._task_metrics.values())

            wall_times = [
                m.wall_time_seconds
                for m in self._task_metrics.values()
                if m.end_time > 0
            ]
            avg_wall = (sum(wall_times) / len(wall_times)) if wall_times else 0.0

            per_task: dict[str, Any] = {}
            for tid, m in self._task_metrics.items():
                per_task[tid] = {
                    "total_tokens": m.total_tokens,
                    "total_cost_usd": m.total_cost_usd,
                    "wall_time_seconds": m.wall_time_seconds,
                    "nodes_executed": m.nodes_executed,
                    "nodes_failed": m.nodes_failed,
                    "retries": m.retries,
                    "success": m.success,
                }

            return {
                "total_tasks": total_tasks,
                "successful_tasks": successful,
                "failed_tasks": failed,
                "total_tokens": total_tokens,
                "total_cost_usd": total_cost,
                "total_nodes_executed": total_nodes_exec,
                "total_nodes_failed": total_nodes_fail,
                "total_retries": total_retries,
                "avg_wall_time_seconds": round(avg_wall, 3),
                "tasks": per_task,
            }
