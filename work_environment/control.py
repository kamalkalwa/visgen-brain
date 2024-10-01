"""Module for defining control mechanisms and restrictions in the system."""

from __future__ import annotations

from typing import Any, Callable, List, Union, Type, Dict, Optional
from enum import Enum
from abc import ABC, abstractmethod
from functools import wraps

from .config import get_config


class Restriction(ABC):
    """Base class for all restrictions."""

    @abstractmethod
    def validate(self, value: Any) -> bool:
        """
        Validate the given value against the restriction.

        Args:
            value: The value to be validated.

        Returns:
            True if the value is valid, False otherwise.
        """

    @abstractmethod
    def format_error(self) -> str:
        """
        Format an error message for the restriction.

        Returns:
            The formatted error message.
        """


class RangeRestriction(Restriction):
    """Restriction for a range of numeric values."""

    def __init__(self, min_value: float, max_value: float):
        self.min_value: float = min_value
        self.max_value: float = max_value

    def validate(self, value: float) -> bool:
        return self.min_value <= value <= self.max_value

    def format_error(self) -> str:
        return f"Value must be between {self.min_value} and {self.max_value}"


class EnumRestriction(Restriction):
    """Restriction for enumerated values."""

    def __init__(self, allowed_values: List[Any]):
        self.allowed_values: List[Any] = allowed_values

    def validate(self, value: Any) -> bool:
        return value in self.allowed_values

    def format_error(self) -> str:
        return f"Value must be one of: {', '.join(map(str, self.allowed_values))}"


class TypeRestriction(Restriction):
    """Restriction for a specific type."""

    def __init__(self, allowed_type: Type):
        self.allowed_type: Type = allowed_type

    def validate(self, value: Any) -> bool:
        return isinstance(value, self.allowed_type)

    def format_error(self) -> str:
        return f"Value must be of type {self.allowed_type.__name__}"


class CustomRestriction(Restriction):
    """Custom restriction with a user-defined validation function."""

    def __init__(self, validation_func: Callable[[Any], bool], error_message: str):
        self.validation_func: Callable[[Any], bool] = validation_func
        self.error_message: str = error_message

    def validate(self, value: Any) -> bool:
        return self.validation_func(value)

    def format_error(self) -> str:
        return self.error_message


class ControlledMixin:
    """Mixin class for objects that are subject to system control."""

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)  # Correctly call the parent class's __init__
        self._controlled_restrictions: Dict[str, List[Restriction]] = {}  # Initialize the attribute here

    def add_restriction(self, attribute: str, restriction: Restriction) -> None:
        """
        Add a restriction for a specific attribute.

        Args:
            attribute: The attribute name.
            restriction: The restriction to be applied.
        """
        if attribute not in self._controlled_restrictions:
            self._controlled_restrictions[attribute] = []
        self._controlled_restrictions[attribute].append(restriction)

    def _validate(self, attribute: str, value: Any) -> None:
        """
        Validate the value against all restrictions for the given attribute.

        Args:
            attribute: The attribute name.
            value: The value to be validated.

        Raises:
            ValueError: If the value violates any restriction.
        """
        if attribute in self._controlled_restrictions:
            for restriction in self._controlled_restrictions[attribute]:
                if not restriction.validate(value):
                    raise ValueError(f"Invalid value for {attribute}: {restriction.format_error()}")

    def __setattr__(self, name: str, value: Any) -> None:
        """
        Override setattr to apply restrictions before setting attribute values.

        Args:
            name: The attribute name.
            value: The value to be set.

        Raises:
            ValueError: If the value violates any restriction.
        """
        self._validate(name, value)
        super().__setattr__(name, value)


class ActionType(Enum):
    """Enumeration of possible action types."""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"


class ActionController:
    """Controller for managing action restrictions."""

    def __init__(self):
        self.action_restrictions: Dict[Type, Dict[ActionType, List[Restriction]]] = {}

    def add_action_restriction(self, cls: Type, action_type: ActionType, restriction: Restriction, error_message: str) -> None:
        """
        Add an action restriction for a specific class and action type.

        Args:
            cls: The class to which the restriction applies.
            action_type: The type of action (CREATE, READ, UPDATE, DELETE).
            restriction: The restriction to be applied.
        """
        if cls not in self.action_restrictions:
            self.action_restrictions[cls] = {}
        if action_type not in self.action_restrictions[cls]:
            self.action_restrictions[cls][action_type] = []
        self.action_restrictions[cls][action_type].append(restriction)

    def check_action(self, obj: Any, action_type: ActionType) -> bool:
        """
        Check if an action is allowed for the given object.

        Args:
            obj: The object on which the action is to be performed.
            action_type: The type of action (CREATE, READ, UPDATE, DELETE).

        Returns:
            True if the action is allowed, False otherwise.
        """
        cls = type(obj)
        if cls in self.action_restrictions and action_type in self.action_restrictions[cls]:
            for restriction in self.action_restrictions[cls][action_type]:
                if not restriction.validate(obj):
                    return False
        return True

    def apply_action_restrictions(self, cls: Type) -> None:
        """
        Apply action restrictions to the given class.

        Args:
            cls: The class to which restrictions should be applied.
        """
        method_map = {
            ActionType.CREATE: "__init__",
            ActionType.READ: "__getattribute__",
            ActionType.UPDATE: "__setattr__",
            ActionType.DELETE: "__delattr__"
        }

        for action_type, method_name in method_map.items():
            if action_type in self.action_restrictions.get(cls, {}):
                original_method = getattr(cls, method_name)
                setattr(cls, method_name, self._create_restricted_method(original_method, action_type))

    def _create_restricted_method(self, original_method: Callable, action_type: ActionType) -> Callable:
        """
        Create a new method with action restrictions applied.

        Args:
            original_method: The original method to be wrapped.
            action_type: The type of action (CREATE, READ, UPDATE, DELETE).

        Returns:
            A new method with action restrictions applied.
        """
        @wraps(original_method)
        def restricted_method(self, *args, **kwargs):
            if not self.check_action(self, action_type):
                raise ValueError(f"{action_type.value.capitalize()} action not allowed")
            return original_method(self, *args, **kwargs)
        return restricted_method


action_controller = ActionController()


class SystemController:
    """Controller for managing system-wide restrictions and controls."""

    def __init__(self):
        self.global_restrictions: Dict[Type, Dict[str, List[Restriction]]] = {}

    def add_global_restriction(self, cls: Type, attribute: str, restriction: Restriction) -> None:
        """
        Add a global restriction for a specific class attribute.

        Args:
            cls: The class to which the restriction applies.
            attribute: The attribute name.
            restriction: The restriction to be applied.
        """
        if cls not in self.global_restrictions:
            self.global_restrictions[cls] = {}
        if attribute not in self.global_restrictions[cls]:
            self.global_restrictions[cls][attribute] = []
        self.global_restrictions[cls][attribute].append(restriction)

    def apply_global_restrictions(self, obj: ControlledMixin) -> None:
        """
        Apply global restrictions to the given object.

        Args:
            obj: The object to which restrictions should be applied.
        """
        cls = type(obj)
        if cls in self.global_restrictions:
            for attribute, restrictions in self.global_restrictions[cls].items():
                for restriction in restrictions:
                    obj.add_restriction(attribute, restriction)

    def setup_action_restrictions(self) -> None:
        """Set up action restrictions for all registered classes."""
        for cls in self.global_restrictions.keys():
            action_controller.apply_action_restrictions(cls)


system_controller = SystemController()
