"""Base model module providing common functionality for all models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4
from pydantic import BaseModel as PydanticBaseModel # Ensure Pydantic's BaseModel is imported

from .control import Restriction

import pytz


class BaseModel(PydanticBaseModel):
    """Base model class with common attributes and methods."""

    id: str = None
    created_at: datetime = None
    updated_at: datetime = None

    # def __init__(self, **kwargs) -> None:
    #     """Initialize the base model with id and timestamps."""
    #     self.id: str = str(uuid4())
    #     self.created_at: datetime = self.now()
    #     self.updated_at: datetime = self.created_at
    #     self._controlled_restrictions: Dict[str, List[Restriction]] = {}


    class Config:
        arbitrary_types_allowed = True  # Allow arbitrary types

    def update(self) -> None:
        """Update the 'updated_at' timestamp."""
        self.updated_at = self.now()

    @classmethod
    def now(cls) -> datetime:
        """Get the current UTC datetime."""
        return datetime.now(timezone.utc)

    @staticmethod
    def localize_datetime(dt: datetime, tz: str = 'UTC') -> datetime:
        """
        Localize a datetime object to the specified timezone.

        Args:
            dt: The datetime object to localize.
            tz: The timezone string. Defaults to 'UTC'.

        Returns:
            A localized datetime object.

        Raises:
            ValueError: If the timezone is invalid.
        """
        try:
            timezone = pytz.timezone(tz)
            return timezone.localize(dt) if dt.tzinfo is None else dt.astimezone(timezone)
        except pytz.exceptions.UnknownTimeZoneError as e:
            raise ValueError(f"Invalid timezone: {tz}") from e

    def __repr__(self) -> str:
        """Return a string representation of the BaseModel for debugging."""
        return f"{self.__class__.__name__}(id={self.id}, created_at={self.created_at})"

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert the InterModuleMessage instance to a dictionary with deep copy of mutable objects.
        """
        def deep_copy_value(value: Any) -> Any:
            if isinstance(value, (dict, list, set)):
                return copy.deepcopy(value)
            return value

        dict_representation = self.dict()
        for key, value in dict_representation.items():
            dict_representation[key] = deep_copy_value(value)
        
        return dict_representation

# Update other classes to use BaseModel.now() instead of datetime.now()

BaseModel.update_forward_refs()