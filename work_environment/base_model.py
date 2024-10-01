"""Base model module providing common functionality for all models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Any, Dict
from uuid import uuid4
from pydantic import BaseModel as PydanticBaseModel, Field  # Ensure Pydantic's BaseModel is imported

from .control import Restriction

import pytz


class BaseModel(PydanticBaseModel):
    """Base model class with common attributes and methods."""

    id: str = Field(default=str(uuid4()))
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)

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

    def to_dict(self, *, include: set[str] | None = None, exclude: set[str] | None = None, by_alias: bool = False, exclude_unset: bool = False, exclude_defaults: bool = False, exclude_none: bool = False, _seen=None) -> Dict[str, Any]:
        if _seen is None:
            _seen = set()

        if id(self) in _seen:
            return {"__ref__": str(id(self))}

        _seen.add(id(self))

        result = {}
        for field_name, field_value in self.__dict__.items():
            if include and field_name not in include:
                continue
            if exclude and field_name in exclude:
                continue

            if isinstance(field_value, BaseModel):
                result[field_name] = field_value.to_dict(_seen=_seen)
            elif isinstance(field_value, list):
                result[field_name] = [
                    item.to_dict(_seen=_seen) if isinstance(item, BaseModel) else item
                    for item in field_value
                ]
            elif isinstance(field_value, dict):
                result[field_name] = {
                    k: v.to_dict(_seen=_seen) if isinstance(v, BaseModel) else v
                    for k, v in field_value.items()
                }
            else:
                result[field_name] = field_value

        _seen.remove(id(self))
        return result

    def to_json(self) -> str:
        """
        Convert the BaseModel instance to a JSON string.

        Returns:
            A JSON string representation of the BaseModel.
        """
        # return json.dumps(self.to_dict())
        return self.json()
# Update other classes to use BaseModel.now() instead of datetime.now()

BaseModel.update_forward_refs()