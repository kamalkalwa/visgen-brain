"""Module for managing meetings within the system."""

from __future__ import annotations

from typing import List, Optional
from datetime import datetime, timedelta

from .base_model import BaseModel
from .agent import Agent
from .project import Project


class Meeting(BaseModel):
    """Represents a meeting within the system."""

    title: str
    meeting_datetime: datetime
    duration: timedelta
    attendees: List['Agent'] = []
    agenda: List[str] = []
    related_project: Optional['Project'] = None
    notes: str = ""

    # def __init__(self, title: str, meeting_datetime: datetime, duration: timedelta):
    #     """
    #     Initialize a Meeting object.

    #     Args:
    #         title: The title of the meeting.
    #         meeting_datetime: The date and time of the meeting.
    #         duration: The duration of the meeting.
    #     """
    #     super().__init__()
    #     self.title: str = title
    #     self.meeting_datetime: datetime = meeting_datetime
    #     self.duration: timedelta = duration
    #     self.attendees: List[Agent] = []
    #     self.agenda: List[str] = []
    #     self.related_project: Optional[Project] = None
    #     self.notes: str = ""

    def add_attendee(self, agent: 'Agent') -> None:
        """
        Add an attendee to the meeting.

        Args:
            agent: The agent to be added as an attendee.
        """
        if agent not in self.attendees:
            self.attendees.append(agent)

    def add_agenda_item(self, item: str) -> None:
        """
        Add an item to the meeting agenda.

        Args:
            item: The agenda item to be added.
        """
        self.agenda.append(item)

    def set_related_project(self, project: Project) -> None:
        """
        Set the project related to the meeting.

        Args:
            project: The project related to the meeting.
        """
        self.related_project = project

    def add_notes(self, notes: str) -> None:
        """
        Add notes to the meeting.

        Args:
            notes: The notes to be added to the meeting.
        """
        self.notes += notes

    def __repr__(self) -> str:
        """Return a string representation of the Meeting."""
        return f"Meeting(title='{self.title}', datetime={self.meeting_datetime}, duration={self.duration})"