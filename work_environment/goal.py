"""Module for representing and managing goals within the system."""

from __future__ import annotations

from typing import List, Optional
from datetime import datetime

from .task import Task
from .base_model import BaseModel


class Goal(BaseModel):
    """Represents a goal within the system."""

    name: str
    description: str
    deadline: Optional[datetime] = None
    tasks: List['Task'] = []
    subgoals: List['Goal'] = []
    parent_goal: Optional['Goal'] = None
    completed: bool = False

    # def __init__(self, name: str, description: str, deadline: Optional[datetime] = None):
    #     """
    #     Initialize a Goal object.

    #     Args:
    #         name: The name of the goal.
    #         description: A description of the goal.
    #         deadline: The deadline for the goal, if any.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.description: str = description
    #     self.deadline: Optional[datetime] = deadline
    #     self.tasks: List[Task] = []
    #     self.subgoals: List[Goal] = []
    #     self.parent_goal: Optional[Goal] = None
    #     self.completed: bool = False

    def add_task(self, task: Task) -> None:
        """
        Add a task to the goal.

        Args:
            task: The task to be added.
        """
        self.tasks.append(task)

    def add_subgoal(self, subgoal: 'Goal') -> None:
        """
        Add a subgoal to the goal.

        Args:
            subgoal: The subgoal to be added.
        """
        self.subgoals.append(subgoal)
        subgoal.parent_goal = self

    def complete(self) -> None:
        """Mark the goal as completed."""
        self.completed = True

    def is_achieved(self) -> bool:
        """
        Check if the goal is achieved.

        Returns:
            True if all tasks and subgoals are completed, False otherwise.
        """
        tasks_completed = all(task.is_completed() for task in self.tasks)
        subgoals_achieved = all(subgoal.is_achieved() for subgoal in self.subgoals)
        return tasks_completed and subgoals_achieved

    def __repr__(self) -> str:
        """Return a string representation of the Goal."""
        return f"Goal(name='{self.name}', completed={self.completed})"