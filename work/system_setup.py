"""Module for setting up system controls and restrictions."""

from typing import Tuple

from .control import system_controller, action_controller, RangeRestriction
from .config import get_config
from .task import Task
from .agent import Agent, PersonalityTrait
from .organization import Team, Department, Organization
from .project import Project


def setup_system_controls() -> None:
    """Set up system controls and restrictions for various entities."""
    _setup_task_restrictions()
    _setup_agent_restrictions()
    _setup_team_restrictions()
    _setup_action_restrictions()
    system_controller.setup_action_restrictions()


def _setup_task_restrictions() -> None:
    """Set up restrictions for Task entities."""
    system_controller.add_global_restriction(
        Task, 'complexity', 
        RangeRestriction(*get_config('task_complexity_range'))
    )
    system_controller.add_global_restriction(
        Task, 'confidence', 
        RangeRestriction(0.0, 1.0)
    )


def _setup_agent_restrictions() -> None:
    """Set up restrictions for Agent entities."""
    system_controller.add_global_restriction(
        Agent, 'cognitive_load', 
        RangeRestriction(0.0, 1.0)
    )
    system_controller.add_global_restriction(
        Agent, 'fatigue', 
        RangeRestriction(0.0, 1.0)
    )
    for trait in PersonalityTrait:
        system_controller.add_global_restriction(
            Agent, 
            f'personality[{trait.name}]', 
            RangeRestriction(*get_config('personality_trait_range'))
        )


def _setup_team_restrictions() -> None:
    """Set up restrictions for Team entities."""
    system_controller.add_global_restriction(
        Team, 'cohesion', 
        RangeRestriction(0.0, 1.0)
    )
    system_controller.add_global_restriction(
        Team, 'communication_effectiveness', 
        RangeRestriction(0.0, 1.0)
    )


def _setup_action_restrictions() -> None:
    """Set up action restrictions for various entities."""
    _setup_agent_action_restrictions()
    _setup_team_action_restrictions()
    _setup_department_action_restrictions()
    _setup_organization_action_restrictions()
    _setup_project_action_restrictions()


def _setup_agent_action_restrictions() -> None:
    """Set up action restrictions for Agent entities."""
    action_controller.add_action_restriction(
        Agent, 'assign_task',
        lambda self, task: len(self.current_tasks) < get_config('max_agent_tasks'),
        f"An agent cannot be assigned more than {get_config('max_agent_tasks')} tasks simultaneously"
    )   


def _setup_team_action_restrictions() -> None:
    """Set up action restrictions for Team entities."""
    action_controller.add_action_restriction(
        Team, 'add_member',
        lambda self, agent: len(self.members) < get_config('max_team_size'),
        f"A team cannot have more than {get_config('max_team_size')} members"
    )


def _setup_department_action_restrictions() -> None:
    """Set up action restrictions for Department entities."""
    action_controller.add_action_restriction(
        Department, 'add_team',
        lambda self, team: len(self.teams) < get_config('max_department_teams'),
        f"A department cannot have more than {get_config('max_department_teams')} teams"
    )


def _setup_organization_action_restrictions() -> None:
    """Set up action restrictions for Organization entities."""
    action_controller.add_action_restriction(
        Organization, 'add_department',
        lambda self, department: len(self.departments) < get_config('max_organization_departments'),
        f"An organization cannot have more than {get_config('max_organization_departments')} departments"
    )


def _setup_project_action_restrictions() -> None:
    """Set up action restrictions for Project entities."""
    action_controller.add_action_restriction(
        Project, 'add_task',
        lambda self, task: len(self.tasks) < get_config('max_project_tasks'),
        f"A project cannot have more than {get_config('max_project_tasks')} tasks"
    )