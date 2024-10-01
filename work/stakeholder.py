"""Module for managing stakeholders and decisions in a project or organization."""

from __future__ import annotations

from typing import List, Optional
from datetime import datetime
from pydantic import validator  # Import validator from Pydantic

from .base_model import BaseModel


class Stakeholder(BaseModel):
    """Represents a stakeholder in a project or organization."""

    name: str
    role: str
    influence_level: int

    @validator('influence_level')
    def validate_influence_level(cls, v):
        if not 1 <= v <= 10:
            raise ValueError("Influence level must be between 1 and 10")
        return v

    communication_preference: str = "Email"
    interests: List[str] = []

    # def __init__(self, name: str, role: str, influence_level: int):
    #     """
    #     Initialize a Stakeholder object.

    #     Args:
    #         name: The name of the stakeholder.
    #         role: The role of the stakeholder.
    #         influence_level: The level of influence the stakeholder has (1-10).

    #     Raises:
    #         ValueError: If influence_level is not between 1 and 10.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.role: str = role
    #     self.set_influence_level(influence_level)
    #     self.communication_preference: str = "Email"
    #     self.interests: List[str] = []

    def set_influence_level(self, level: int) -> None:
        """
        Set the influence level of the stakeholder.

        Args:
            level: The level of influence (1-10).

        Raises:
            ValueError: If level is not between 1 and 10.
        """
        if not 1 <= level <= 10:
            raise ValueError("Influence level must be between 1 and 10")
        self.influence_level: int = level

    def add_interest(self, interest: str) -> None:
        """
        Add an interest to the stakeholder's list of interests.

        Args:
            interest: The interest to add.
        """
        self.interests.append(interest)

    def __repr__(self) -> str:
        """Return a string representation of the Stakeholder."""
        return f"Stakeholder(name='{self.name}', role='{self.role}', influence_level={self.influence_level})"


class Decision(BaseModel):
    """Represents a decision made within a project or organization."""

    title: str
    description: str
    made_by: str
    date: Optional[datetime] = None
    rationale: str = ""
    stakeholders: List['Stakeholder'] = []
    impacts: List[str] = []

    # def __init__(self, title: str, description: str, made_by: str, date: Optional[datetime] = None):
    #     """
    #     Initialize a Decision object.

    #     Args:
    #         title: The title of the decision.
    #         description: A description of the decision.
    #         made_by: The name of the person who made the decision.
    #         date: The date when the decision was made. Defaults to current time if not provided.
    #     """
    #     super().__init__()
    #     self.title: str = title
    #     self.description: str = description
    #     self.made_by: str = made_by
    #     self.date: datetime = date or self.now()
    #     self.rationale: str = ""
    #     self.stakeholders: List[Stakeholder] = []
    #     self.impacts: List[str] = []

    def add_stakeholder(self, stakeholder: 'Stakeholder') -> None:
        """
        Add a stakeholder affected by the decision.

        Args:
            stakeholder: The stakeholder to add.
        """
        self.stakeholders.append(stakeholder)

    def add_impact(self, impact: str) -> None:
        """
        Add an impact of the decision.

        Args:
            impact: The impact to add.
        """
        self.impacts.append(impact)

    def __repr__(self) -> str:
        """Return a string representation of the Decision."""
        return f"Decision(title='{self.title}', made_by='{self.made_by}', date={self.date})"