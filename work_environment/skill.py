"""Module for defining skills, knowledge, and roles in the simulation."""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List
from enum import Enum
from pydantic import validator  # Import validator from Pydantic

from .base_model import BaseModel


class Skill(BaseModel):
    """Represents a skill that an agent can possess."""

    name: str
    level: int

    @validator('level')
    def validate_level(cls, v):
        if not 1 <= v <= 10:
            raise ValueError("Skill level must be between 1 and 10")
        return v

    last_used: Optional[datetime] = None

    # def __init__(self, name: str, level: int):
    #     """
    #     Initialize a Skill object.

    #     Args:
    #         name: The name of the skill.
    #         level: The proficiency level of the skill (1-10).

    #     Raises:
    #         ValueError: If the level is not between 1 and 10.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     if not 1 <= level <= 10:
    #         raise ValueError("Skill level must be between 1 and 10")
    #     self.level: int = level
    #     self.last_used: Optional[datetime] = None

    def use_skill(self) -> None:
        """Mark the skill as used, updating the last_used timestamp."""
        self.last_used = self.now()

    def decay_skill(self, days_since_last_use: int) -> None:
        """
        Decay the skill level based on time since last use.

        Args:
            days_since_last_use: Number of days since the skill was last used.
        """
        decay_rate: float = 0.1  # 10% decay per 30 days of disuse
        decay: float = (days_since_last_use / 30) * decay_rate
        self.level = max(1, self.level - int(decay))

    def __repr__(self) -> str:
        """Return a string representation of the Skill."""
        return f"Skill(name='{self.name}', level={self.level})"


class Knowledge(BaseModel):
    """Represents a piece of knowledge that an agent can possess."""

    topic: str
    details: str
    confidence: float = 1.0  # 0.0 - 1.0

    # def __init__(self, topic: str, details: str):
    #     """
    #     Initialize a Knowledge object.

    #     Args:
    #         topic: The topic of the knowledge.
    #         details: Detailed information about the knowledge.
    #     """
    #     super().__init__()
    #     self.topic: str = topic
    #     self.details: str = details
    #     self.confidence: float = 1.0  # 0.0 - 1.0

    def apply_knowledge(self) -> None:
        """Apply the knowledge, increasing confidence."""
        self.confidence = min(1.0, self.confidence + 0.1)

    def forget_knowledge(self) -> None:
        """Simulate forgetting, decreasing confidence."""
        self.confidence = max(0.0, self.confidence - 0.1)

    def __repr__(self) -> str:
        """Return a string representation of the Knowledge."""
        return f"Knowledge(topic='{self.topic}', confidence={self.confidence:.2f})"


class RoleLevel(Enum):
    """Enumeration of possible role levels."""

    JUNIOR = 1
    INTERMEDIATE = 2
    SENIOR = 3
    LEAD = 4


class Role(BaseModel):
    """Represents a role that an agent can have within an organization."""

    title: str
    responsibilities: List[str]
    required_skills: List['Skill'] = []
    level: RoleLevel
    permissions: List[str] = []

    # def __init__(self, title: str, responsibilities: List[str], level: RoleLevel):
    #     """
    #     Initialize a Role object.

    #     Args:
    #         title: The title of the role.
    #         responsibilities: List of responsibilities associated with the role.
    #         level: The level of the role.
    #     """
    #     super().__init__()
    #     self.title: str = title
    #     self.responsibilities: List[str] = responsibilities
    #     self.required_skills: List[Skill] = []
    #     self.level: RoleLevel = level
    #     self.permissions: List[str] = []

    def add_required_skill(self, skill: 'Skill') -> None:
        """
        Add a required skill to the role.

        Args:
            skill: The skill to add as a requirement.
        """
        self.required_skills.append(skill)

    def add_permission(self, permission: str) -> None:
        """
        Add a permission to the role.

        Args:
            permission: The permission to add to the role.
        """
        self.permissions.append(permission)

    def __repr__(self) -> str:
        """Return a string representation of the Role."""
        return f"Role(title='{self.title}', level={self.level.name})"