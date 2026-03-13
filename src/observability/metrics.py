"""Metrics collection for task execution monitoring."""

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class TaskMetrics:
    """Metrics for a single task execution."""
    task_id: str
    started_at: datetime = field(default_factory=datetime.utcnow)
    ended_at: Optional[datetime] = None
    nodes_created: int = 0
    tool_calls: int = 0
    llm_calls: int = 0
    retries: int = 0
    errors: int = 0
    success: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.ended_at is None:
            return None
        return (self.ended_at - self.started_at).total_seconds()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "duration_seconds": self.duration_seconds,
            "nodes_created": self.nodes_created,
            "tool_calls": self.tool_calls,
            "llm_calls": self.llm_calls,
            "retries": self.retries,
            "errors": self.errors,
            "success": self.success,
        }


class MetricsCollector:
    """
    Collects and aggregates metrics for task execution.

    Features:
    - Start/end task lifecycle tracking
    - Record nodes, tool calls, retries, errors
    - Per-task and aggregate dashboards
    """

    def __init__(self):
        self._tasks: Dict[str, TaskMetrics] = {}
        self._completed_tasks: List[str] = []

    def start_task(self, task_id: str, metadata: Optional[Dict[str, Any]] = None) -> TaskMetrics:
        """Start tracking a new task."""
        metrics = TaskMetrics(task_id=task_id, metadata=metadata or {})
        self._tasks[task_id] = metrics
        return metrics

    def end_task(self, task_id: str, success: bool = True):
        """Mark a task as ended."""
        if task_id not in self._tasks:
            raise KeyError(f"Task {task_id} not found")
        self._tasks[task_id].ended_at = datetime.utcnow()
        self._tasks[task_id].success = success
        self._completed_tasks.append(task_id)

    def record_node(self, task_id: str, count: int = 1):
        """Record node creation for a task."""
        if task_id in self._tasks:
            self._tasks[task_id].nodes_created += count

    def record_tool_call(self, task_id: str, count: int = 1):
        """Record tool call for a task."""
        if task_id in self._tasks:
            self._tasks[task_id].tool_calls += count

    def record_llm_call(self, task_id: str, count: int = 1):
        """Record LLM call for a task."""
        if task_id in self._tasks:
            self._tasks[task_id].llm_calls += count

    def record_retry(self, task_id: str, count: int = 1):
        """Record retry for a task."""
        if task_id in self._tasks:
            self._tasks[task_id].retries += count

    def record_error(self, task_id: str, count: int = 1):
        """Record error for a task."""
        if task_id in self._tasks:
            self._tasks[task_id].errors += count

    def get_task_metrics(self, task_id: str) -> Optional[TaskMetrics]:
        """Get metrics for a specific task."""
        return self._tasks.get(task_id)

    def get_dashboard(self) -> Dict[str, Any]:
        """Get aggregate dashboard metrics."""
        completed = [self._tasks[tid] for tid in self._completed_tasks if tid in self._tasks]
        total_tasks = len(self._tasks)
        completed_count = len(completed)
        success_count = sum(1 for t in completed if t.success)

        total_nodes = sum(t.nodes_created for t in self._tasks.values())
        total_tool_calls = sum(t.tool_calls for t in self._tasks.values())
        total_llm_calls = sum(t.llm_calls for t in self._tasks.values())
        total_retries = sum(t.retries for t in self._tasks.values())
        total_errors = sum(t.errors for t in self._tasks.values())

        durations = [t.duration_seconds for t in completed if t.duration_seconds is not None]
        avg_duration = sum(durations) / len(durations) if durations else 0.0

        return {
            "total_tasks": total_tasks,
            "completed_tasks": completed_count,
            "success_rate": success_count / completed_count if completed_count > 0 else 0.0,
            "avg_duration_seconds": round(avg_duration, 2),
            "total_nodes": total_nodes,
            "total_tool_calls": total_tool_calls,
            "total_llm_calls": total_llm_calls,
            "total_retries": total_retries,
            "total_errors": total_errors,
        }

    def clear(self):
        """Clear all metrics."""
        self._tasks.clear()
        self._completed_tasks.clear()
