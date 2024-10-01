"""Module for managing work-related entities and operations."""

from __future__ import annotations

from typing import List, Dict, Optional
from datetime import datetime, timezone
from .task import Task, TaskStatus, TaskPriority
from .base_model import BaseModel
# from .control import ControlledMixin, system_controller


class Work(BaseModel):
    """Represents a work item with associated tasks and status."""

    name: str
    description: str
    tasks: Dict[str, 'Task'] = {}
    created_at: datetime = BaseModel.now()
    updated_at: datetime = created_at
    status: str = "In Progress"

    # def __init__(self, name: str, description: str):
    #     """
    #     Initialize a Work object.

    #     Args:
    #         name: The name of the work item.
    #         description: A description of the work item.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.description: str = description
    #     self.tasks: Dict[str, Task] = {}
    #     self.created_at: datetime = BaseModel.now()
    #     self.updated_at: datetime = self.created_at
    #     self.status: str = "In Progress"

    #     system_controller.apply_global_restrictions(self)

    def add_task(self, task: 'Task') -> None:
        """Add a task to the work item."""
        self.tasks[task.id] = task
        self._update_timestamp()

    def remove_task(self, task_id: str) -> None:
        """Remove a task from the work item."""
        if task_id in self.tasks:
            del self.tasks[task_id]
            self._update_timestamp()

    def get_task(self, task_id: str) -> Optional['Task']:
        """Get a task by its ID."""
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> List['Task']:
        """Get all tasks associated with this work item."""
        return list(self.tasks.values())

    def get_tasks_by_status(self, status: 'TaskStatus') -> List['Task']:
        """Get all tasks with a specific status."""
        return [task for task in self.tasks.values() if task.status == status]

    def get_tasks_by_priority(self, priority: 'TaskPriority') -> List['Task']:
        """Get all tasks with a specific priority."""
        return [task for task in self.tasks.values() if task.priority == priority]

    def get_overdue_tasks(self) -> List['Task']:
        """Get all overdue tasks."""
        return [task for task in self.tasks.values() if task.is_overdue()]

    def update_task_status(self, task_id: str, new_status: 'TaskStatus') -> None:
        """Update the status of a specific task."""
        if task := self.tasks.get(task_id):
            task.update_status(new_status)
            self._update_timestamp()

    def get_completion_percentage(self) -> float:
        """Calculate the completion percentage of all tasks."""
        if not self.tasks:
            return 0.0
        completed_tasks = len(self.get_tasks_by_status(TaskStatus.COMPLETED))
        return (completed_tasks / len(self.tasks)) * 100

    def get_critical_path(self) -> List['Task']:
        """
        Get the critical path of tasks.

        This is a simplified critical path calculation.
        For a more accurate calculation, consider task durations and dependencies.
        """
        return sorted(self.tasks.values(), key=lambda t: t.priority.value, reverse=True)

    def update_status(self) -> None:
        """Update the overall status of the work item based on task statuses."""
        if all(task.is_completed() for task in self.tasks.values()):
            self.status = "Completed"
        elif any(task.status == TaskStatus.IN_PROGRESS for task in self.tasks.values()):
            self.status = "In Progress"
        else:
            self.status = "Not Started"
        self._update_timestamp()

    def _update_timestamp(self) -> None:
        """Update the 'updated_at' timestamp."""
        self.updated_at = BaseModel.now()

    def __str__(self) -> str:
        """Return a string representation of the Work object."""
        return f"Work: {self.name} (Status: {self.status}, Tasks: {len(self.tasks)})"

    def __repr__(self) -> str:
        """Return a string representation of the Work object for debugging."""
        return (f"Work(name='{self.name}', status='{self.status}', "
                f"tasks_count={len(self.tasks)})")