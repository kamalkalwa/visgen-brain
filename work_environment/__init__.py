"""Work package initialization."""

from __future__ import annotations

from .task import Task, TaskPriority, TaskStatus
from .project import Project, Milestone
from .agent import Agent, PersonalityTrait
from .organization import Team, Department, Organization
from .skill import Skill, Knowledge, Role, RoleLevel
from .workflow import Workflow, WorkflowStep
from .resource import Resource
from .meeting import Meeting
from .goal import Goal
from .stakeholder import Stakeholder, Decision
from .control import (
    Restriction,
    RangeRestriction,
    EnumRestriction,
    TypeRestriction,
    CustomRestriction,
    SystemController,
    system_controller,
    ControlledMixin,
)
from .system_setup import setup_system_controls

__all__ = [
    'Task', 'TaskPriority', 'TaskStatus',
    'Project', 'Milestone',
    'Agent', 'PersonalityTrait',
    'Team', 'Department', 'Organization',
    'Skill', 'Knowledge', 'Role', 'RoleLevel',
    'Workflow', 'WorkflowStep',
    'Resource',
    'Meeting',
    'Goal',
    'Stakeholder', 'Decision',
    'Restriction', 'RangeRestriction', 'EnumRestriction', 'TypeRestriction', 'CustomRestriction',
    'SystemController', 'system_controller', 'ControlledMixin',
    'setup_system_controls',
]

# # Call setup_system_controls at the end of __init__.py
# setup_system_controls()