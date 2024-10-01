"""Module for defining and managing projects in the simulation."""

from __future__ import annotations

from typing import List, Optional, TYPE_CHECKING
from datetime import datetime

from .base_model import BaseModel
# from .agent import Agent

if TYPE_CHECKING:
    from .agent import Agent
    from .stakeholder import Stakeholder
    from .task import Task

class Milestone(BaseModel):
    """Represents a milestone in a project."""

    name: str
    description: str
    due_date: datetime
    tasks: List['Task'] = []
    completed: bool = False

    # def __init__(self, name: str, description: str, due_date: datetime):
    #     """
    #     Initialize a Milestone object.

    #     Args:
    #         name: The name of the milestone.
    #         description: A description of the milestone.
    #         due_date: The due date for the milestone.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.description: str = description
    #     self.due_date: datetime = due_date
    #     self.tasks: List[Task] = []
    #     self.completed: bool = False

    def add_task(self, task: 'Task') -> None:
        """Add a task to the milestone."""
        self.tasks.append(task)

    def complete(self) -> None:
        """Mark the milestone as completed."""
        self.completed = True


class Project(BaseModel):
    """Represents a project in the simulation."""

    name: str
    description: str
    tasks: List['Task'] = []
    team_members: List['Agent'] = []
    milestones: List['Milestone'] = []
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    stakeholders: List['Stakeholder'] = []
    status: str = "Not Started"

    # def __init__(self, name: str, description: str):
    #     """
    #     Initialize a Project object.

    #     Args:
    #         name: The name of the project.
    #         description: A description of the project.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.description: str = description
    #     self.tasks: List[Task] = []
    #     self.team_members: List[Agent] = []
    #     self.milestones: List[Milestone] = []
    #     self.start_date: Optional[datetime] = None
    #     self.end_date: Optional[datetime] = None
    #     self.stakeholders: List[Stakeholder] = []
    #     self.status: str = "Not Started"

    def add_task(self, task: 'Task') -> None:
        """Add a task to the project."""
        self.tasks.append(task)

    def add_team_member(self, agent: 'Agent') -> None:
        """Add a team member to the project."""
        self.team_members.append(agent)

    def add_milestone(self, milestone: 'Milestone') -> None:
        """Add a milestone to the project."""
        self.milestones.append(milestone)

    def set_dates(self, start_date: datetime, end_date: datetime) -> None:
        """
        Set the start and end dates for the project.

        Args:
            start_date: The start date of the project.
            end_date: The end date of the project.
        """
        self.start_date = start_date
        self.end_date = end_date

    def update_status(self, status: str) -> None:
        """
        Update the status of the project.

        Args:
            status: The new status of the project.
        """
        self.status = status

    def add_stakeholder(self, stakeholder: 'Stakeholder') -> None:
        """Add a stakeholder to the project."""
        self.stakeholders.append(stakeholder)

    def get_completion_percentage(self) -> float:
        """
        Calculate the completion percentage of the project.

        Returns:
            The completion percentage as a float between 0 and 100.
        """
        if not self.tasks:
            return 0.0
        completed_tasks = sum(1 for task in self.tasks if task.status == "Completed")
        return (completed_tasks / len(self.tasks)) * 100

    def __str__(self) -> str:
        """Return a string representation of the Project."""
        return f"Project: {self.name} (Status: {self.status})"

    def __repr__(self) -> str:
        """Return a string representation of the Project for debugging."""
        return f"Project(name='{self.name}', status='{self.status}', tasks={len(self.tasks)})"