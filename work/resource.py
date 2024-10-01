"""Module for managing resources that can be assigned to projects or tasks."""

from __future__ import annotations

from typing import List, Union, TYPE_CHECKING

from .base_model import BaseModel

if TYPE_CHECKING:
    from .project import Project
    from .task import Task


class Resource(BaseModel):
    """Represents a resource that can be assigned to projects or tasks."""

    name: str
    resource_type: str
    quantity: int
    assigned_to: List[Union['Project', 'Task']] = []

    # def __init__(self, name: str, resource_type: str, quantity: int):
    #     """
    #     Initialize a Resource object.

    #     Args:
    #         name: The name of the resource.
    #         resource_type: The type of the resource.
    #         quantity: The available quantity of the resource.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.resource_type: str = resource_type
    #     self.quantity: int = quantity
    #     self.assigned_to: List[Union[Project, Task]] = []

    def assign(self, item: Union['Project', 'Task']) -> None:
        """
        Assign the resource to a project or task.

        Args:
            item: The project or task to assign the resource to.
        """
        if self.quantity > 0:
            self.assigned_to.append(item)
            self.quantity -= 1
        else:
            raise ValueError("No available quantity to assign")

    def unassign(self, item: Union['Project', 'Task']) -> None:
        """
        Unassign the resource from a project or task.

        Args:
            item: The project or task to unassign the resource from.

        Raises:
            ValueError: If the item is not assigned to this resource.
        """
        if item in self.assigned_to:
            self.assigned_to.remove(item)
            self.quantity += 1
        else:
            raise ValueError("Item is not assigned to this resource")

    def __repr__(self) -> str:
        """Return a string representation of the Resource."""
        return f"Resource(name='{self.name}', type='{self.resource_type}', quantity={self.quantity})"