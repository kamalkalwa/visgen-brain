"""Module for defining organizational structures and related entities."""

from __future__ import annotations

from typing import List, Dict, Optional
from .agent import Agent
from .project import Project
from .workflow import Workflow
from .task import Task
from .skill import Skill, Knowledge, Role
from .base_model import BaseModel
from pydantic import Field  # Import validator from Pydantic



class Team(BaseModel):
    """Represents a team within an organization."""

    name: str
    members: List['Agent'] = []  # Default to an empty list
    projects: List['Project'] = []  # Default to an empty list
    cohesion: float = 0.5  # Default value
    communication_effectiveness: float = 0.5  # Default value

    # def __init__(self, name: str):
    #     """
    #     Initialize a Team object.

    #     Args:
    #         name: The name of the team.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.members: List[Agent] = []
    #     self.projects: List[Project] = []
    #     self.cohesion: float = 0.5  # 0.0 - 1.0
    #     self.communication_effectiveness: float = 0.5  # 0.0 - 1.0

    def add_member(self, agent: 'Agent') -> None:
        """
        Add a member to the team.

        Args:
            agent: The agent to be added as a team member.
        """
        self.members.append(agent)

    def assign_project(self, project: 'Project') -> None:
        """
        Assign a project to the team.

        Args:
            project: The project to be assigned to the team.
        """
        self.projects.append(project)

    def update_team_dynamics(self) -> None:
        """Update the team's cohesion and communication effectiveness based on member personalities."""
        if not self.members:
            return

        self.cohesion = sum(m.personality.get(PersonalityTrait.AGREEABLENESS, 0) for m in self.members) / len(self.members)
        self.communication_effectiveness = sum(m.personality.get(PersonalityTrait.EXTRAVERSION, 0) for m in self.members) / len(self.members)

    def __repr__(self) -> str:
        return f"Team(name={self.name}, members={len(self.members)}, projects={len(self.projects)})"


class Department(BaseModel):
    """Represents a department within an organization."""

    name: str
    teams: List['Team'] = Field(default_factory=list)  # Default to an empty list
    head: Optional['Agent'] = None

    # def __init__(self, name: str):
    #     """
    #     Initialize a Department object.

    #     Args:
    #         name: The name of the department.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.teams: List[Team] = []
    #     self.head: Optional[Agent] = None

    def add_team(self, team: Team) -> None:
        """
        Add a team to the department.

        Args:
            team: The team to be added to the department.
        """
        self.teams.append(team)

    def set_department_head(self, agent: 'Agent') -> None:
        """
        Set the head of the department.

        Args:
            agent: The agent to be set as the department head.
        """
        self.head = agent

    def __repr__(self) -> str:
        return f"Department(name={self.name}, teams={len(self.teams)}, head={self.head.name if self.head else 'None'})"


class Organization(BaseModel):
    """Represents an organization with departments, workflows, and culture."""

    name: str
    departments: List['Department'] = Field(default_factory=list)  # Default to an empty list
    workflows: List['Workflow'] = Field(default_factory=list)  # Default to an empty list
    culture: Dict[str, float] = Field(default_factory=dict)  # Default to an empty dictionary

    # def __init__(self, name: str):
    #     """
    #     Initialize an Organization object.

    #     Args:
    #         name: The name of the organization.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.departments: List[Department] = []
    #     self.workflows: List[Workflow] = []
    #     self.culture: Dict[str, float] = {}  # e.g., {'innovation': 0.8, 'risk-taking': 0.6}

    def add_department(self, department: 'Department') -> None:
        """
        Add a department to the organization.

        Args:
            department: The department to be added to the organization.
        """
        self.departments.append(department)

    def add_workflow(self, workflow: 'Workflow') -> None:
        """
        Add a workflow to the organization.

        Args:
            workflow: The workflow to be added to the organization.
        """
        self.workflows.append(workflow)

    def set_culture_value(self, aspect: str, value: float) -> None:
        """
        Set a cultural value for the organization.

        Args:
            aspect: The cultural aspect to be set.
            value: The value for the cultural aspect (0.0 to 1.0).

        Raises:
            ValueError: If the value is not between 0.0 and 1.0.
        """
        if not 0.0 <= value <= 1.0:
            raise ValueError("Culture value must be between 0.0 and 1.0")
        self.culture[aspect] = value

    def __repr__(self) -> str:
        return f"Organization(name={self.name}, departments={len(self.departments)}, workflows={len(self.workflows)})"