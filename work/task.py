"""Module for defining and managing tasks in the simulation."""

from __future__ import annotations

import uuid
from typing import List, Dict, Any, Optional, Set, TYPE_CHECKING
from datetime import datetime, timedelta, timezone
from enum import Enum
from pydantic import Field  # Add Field import
import copy
from .base_model import BaseModel

# if TYPE_CHECKING:
#     from .agent import Agent


class TaskPriority(Enum):
    """Enumeration of task priority levels."""
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class TaskStatus(Enum):
    """Enumeration of task status states."""
    PENDING = 'Pending'
    IN_PROGRESS = 'In Progress'
    WAITING = 'Waiting'
    BLOCKED = 'Blocked'
    IN_REVIEW = 'In Review'
    COMPLETED = 'Completed'
    FAILED = "failed"

class Task(BaseModel):
    """Represents a task in the simulation."""

    description: str
    type: str = Field(default='task')  # Fixed value
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    task_type: Optional[str] = Field(default=None)
    priority: Optional[TaskPriority] = Field(default=None)
    deadline: Optional[datetime] = Field(default=None) #
    parent_task_id: Optional[str] = Field(default=None)
    child_task_ids: Set[str] = Field(default_factory=set)
    source: Dict[str, str] = Field(default_factory=dict)
    destination: Dict[str, str] = Field(default_factory=dict)
    data: Dict[str, Any] = Field(default_factory=dict)
    parameters: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[Dict[str, Any]] = Field(default=None)
    confidence: Optional[float] = Field(default=1.0)  # Made optional
    dependencies: Optional[Set[str]] = Field(default_factory=set)  # Made optional
    completed_dependencies: Optional[Set[str]] = Field(default_factory=set)  # Made optional
    estimated_time: Optional[timedelta] = Field(default_factory=timedelta)  # Made optional
    actual_time: Optional[timedelta] = Field(default_factory=timedelta)  # Made optional
    assigned_to: Optional[str] = Field(default=None)
    complexity: Optional[int] = Field(default=1)  # Made optional
    is_recurring: Optional[bool] = Field(default=False)  # Made optional
    recurrence_pattern: Optional[str] = Field(default=None)
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)


    # def __init__(self, *args, **kwargs):
    #     """
    #     Initialize a Task object.

    #     Args:
    #         description: A description of the task.
    #         task_type: The type of the task.
    #         priority: The priority level of the task.
    #         Other attributes can also be passed as keyword arguments.
    #     """
    #     super().__init__()
    #     self.description: str = kwargs.get('description')
    #     self.type: str = 'task'  # Fixed value
    #     self.status: TaskStatus = TaskStatus.PENDING  # Default value
    #     self.priority: Optional[TaskPriority] = kwargs.get('priority')
    #     self.deadline: Optional[datetime] = kwargs.get('deadline')
    #     self.parent_task_id: Optional[str] = kwargs.get('parent_task_id')
    #     self.child_task_ids: Optional[Set[str]] = kwargs.get('child_task_ids', set())
    #     self.task_type: Optional[str] = kwargs.get('task_type')
    #     self.source: Optional[Dict[str, str]] = kwargs.get('source', {})
    #     self.destination: Optional[Dict[str, str]] = kwargs.get('destination', {})
    #     self.data: Optional[Dict[str, Any]] = kwargs.get('data', {})
    #     self.parameters: Optional[Dict[str, Any]] = kwargs.get('parameters', {})
    #     self.result: Optional[Dict[str, Any]] = kwargs.get('result')
    #     self.confidence: Optional[float] = kwargs.get('confidence', 1.0)
    #     self.dependencies: Optional[Set[str]] = kwargs.get('dependencies', set())
    #     self.completed_dependencies: Optional[Set[str]] = kwargs.get('completed_dependencies', set())
    #     self.estimated_time: Optional[timedelta] = kwargs.get('estimated_time', timedelta(0))
    #     self.actual_time: Optional[timedelta] = kwargs.get('actual_time', timedelta(0))
    #     self.assigned_to: Optional[Agent] = kwargs.get('assigned_to')
    #     self.complexity: Optional[int] = kwargs.get('complexity', 1)
    #     self.is_recurring: Optional[bool] = kwargs.get('is_recurring', False)
    #     self.recurrence_pattern: Optional[str] = kwargs.get('recurrence_pattern')
    #     self.context: Optional[Dict[str, Any]] = kwargs.get('context', {})
    #     self.metadata: Optional[Dict[str, Any]] = kwargs.get('metadata', {})


    def update_status(self, new_status: TaskStatus) -> None:
        """
        Update the status of the task.

        Args:
            new_status: The new status to set for the task.
        """
        self.status = new_status
        self.updated_at = self.now()

    def update_time_spent(self, time_spent: timedelta) -> None:
        """
        Update the actual time spent on the task.

        Args:
            time_spent: The additional time spent on the task.
        """
        self.actual_time += time_spent
        self.updated_at = self.now()

    def add_child_task(self, child_task: Task) -> None:
        """
        Add a child task to this task.

        Args:
            child_task: The child task to add.
        """
        self.child_task_ids.add(child_task.id)
        child_task.parent_task_id = self.id

    def add_dependency(self, dependency: Task) -> None:
        """
        Add a dependency to this task.

        Args:
            dependency: The task that this task depends on.
        """
        self.dependencies.add(dependency.id)

    def complete_dependency(self, dependency: Task) -> None:
        """
        Mark a dependency as completed.

        Args:
            dependency: The completed dependency task.
        """
        if dependency.id in self.dependencies:
            self.completed_dependencies.add(dependency.id)

    def is_completed(self) -> bool:
        """Check if the task is completed."""
        return self.status == TaskStatus.COMPLETED

    def can_start(self) -> bool:
        """Check if the task can be started based on its dependencies."""
        return len(self.dependencies) == len(self.completed_dependencies)

    def set_deadline(self, deadline: datetime) -> None:
        """
        Set the deadline for the task.

        Args:
            deadline: The deadline to set for the task.
        """
        self.deadline = deadline
        self.updated_at = self.now()

    def is_overdue(self) -> bool:
        """Check if the task is overdue."""
        return self.deadline is not None and self.now() > self.deadline

    def __repr__(self) -> str:
        """Return a string representation of the Task."""
        return f"Task(id={self.id}, type={self.task_type}, status={self.status.value})"

class TaskInput(BaseModel):
    """Schema for task input data."""
    
    id: str = Field(..., description="Unique identifier for the task")
    description: str = Field(..., description="A brief description of the task")
    type:str = Field(..., description="Type of entity")
    status: str = Field("Pending", description="Current status of the task (e.g., 'Pending', 'In Progress', 'Completed')")
    task_type: Optional[str] = Field(None, description="The type of the task (e.g., 'development', 'testing')")
    priority: Optional[str] = Field(None, description="Priority level of the task (e.g., 'low', 'medium', 'high')")
    assigned_to: Optional[str] = Field(None, description="ID of the agent assigned to the task")
    due_date: Optional[datetime] = Field(None, description="Due date for the task completion")
    estimated_time: Optional[float] = Field(None, description="Estimated time to complete the task in hours")
    actual_time: Optional[float] = Field(None, description="Actual time spent on the task in hours")
    required_skills: Optional[List[str]] = Field(None, description="List of skills required to complete the task")
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow, description="Timestamp when the task was created")
    updated_at: Optional[datetime] = Field(None, description="Timestamp when the task was last updated")
    dependencies: Optional[List[str]] = Field(default_factory=list, description="List of task IDs that this task depends on")
    tags: Optional[List[str]] = Field(default_factory=list, description="List of tags associated with the task for categorization")
    recurrence_pattern: Optional[str] = Field(None, description="Pattern for recurring tasks (e.g., 'daily', 'weekly')")
    complexity: Optional[int] = Field(None, description="Complexity level of the task (1-5 scale)")
    # assigned_to: Optional[Agent] = None
    context: Optional[Dict[str, Any]] = Field(None, description="Context")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Context")
