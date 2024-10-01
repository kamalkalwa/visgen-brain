"""Module for handling events in the simulation."""

from __future__ import annotations

from typing import Dict, Any, List, Callable, Optional
from datetime import datetime
from uuid import uuid4


class Event:
    """Represents an event in the simulation."""

    def __init__(self, event_type: str, entity_id: str, data: Dict[str, Any]):
        """
        Initialize an Event object.

        Args:
            event_type: The type of the event.
            entity_id: The ID of the entity associated with the event.
            data: Additional data associated with the event.
        """
        self.id: str = str(uuid4())
        self.event_type: str = event_type
        self.entity_id: str = entity_id
        self.data: Dict[str, Any] = data
        self.timestamp: datetime = datetime.utcnow()

    def __repr__(self) -> str:
        """Return a string representation of the Event."""
        return (f"Event(type={self.event_type}, entity_id={self.entity_id}, "
                f"timestamp={self.timestamp})")


class EventManager:
    """Manages events and their listeners."""

    def __init__(self):
        """Initialize an EventManager object."""
        self.events: List[Event] = []
        self.listeners: Dict[str, List[Callable[[Event], None]]] = {}

    def add_event(self, event: Event) -> None:
        """
        Add an event and notify its listeners.

        Args:
            event: The event to add.
        """
        self.events.append(event)
        self._notify_listeners(event)

    def add_listener(self, event_type: str, listener: Callable[[Event], None]) -> None:
        """
        Add a listener for a specific event type.

        Args:
            event_type: The type of event to listen for.
            listener: The callback function to be called when the event occurs.
        """
        if event_type not in self.listeners:
            self.listeners[event_type] = []
        self.listeners[event_type].append(listener)

    def _notify_listeners(self, event: Event) -> None:
        """
        Notify all listeners of an event.

        Args:
            event: The event to notify listeners about.
        """
        for listener in self.listeners.get(event.event_type, []):
            try:
                listener(event)
            except Exception as e:
                print(f"Error in event listener: {e}")

    def get_events_by_type(self, event_type: str) -> List[Event]:
        """
        Get all events of a specific type.

        Args:
            event_type: The type of events to retrieve.

        Returns:
            A list of events of the specified type.
        """
        return [event for event in self.events if event.event_type == event_type]

    def clear_events(self) -> None:
        """Clear all events from the manager."""
        self.events.clear()


event_manager = EventManager()


def track_event(event_type: str) -> Callable:
    """
    Decorator to track method calls as events.

    Args:
        event_type: The type of event to create.

    Returns:
        A decorator function.
    """
    def decorator(func: Callable) -> Callable:
        def wrapper(self, *args: Any, **kwargs: Any) -> Any:
            result = func(self, *args, **kwargs)
            event_data = {
                "method": func.__name__,
                "args": args,
                "kwargs": kwargs,
                "result": result
            }
            event = Event(event_type, getattr(self, 'id', str(id(self))), event_data)
            event_manager.add_event(event)
            return result
        return wrapper
    return decorator