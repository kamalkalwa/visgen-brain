"""Module for defining and managing workflows."""

from __future__ import annotations

from typing import List, Optional, Callable
from .base_model import BaseModel


class WorkflowStep(BaseModel):
    """Represents a single step in a workflow."""

    name: str
    description: str
    next_steps: List[WorkflowStep] = []
    condition: Optional[Callable[[], bool]] = None

    # def __init__(self, name: str, description: str):
    #     """
    #     Initialize a WorkflowStep object.

    #     Args:
    #         name: The name of the workflow step.
    #         description: A description of the workflow step.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.description: str = description
    #     self.next_steps: List[WorkflowStep] = []
    #     self.condition: Optional[Callable[[], bool]] = None

    def add_next_step(self, step: WorkflowStep, condition: Optional[Callable[[], bool]] = None) -> None:
        """
        Add a next step to the current workflow step.

        Args:
            step: The next step to add.
            condition: An optional condition for executing the next step.
        """
        self.next_steps.append(step)
        if condition:
            self.condition = condition

    def __repr__(self) -> str:
        """Return a string representation of the WorkflowStep."""
        return f"WorkflowStep(name='{self.name}', description='{self.description}')"


class Workflow(BaseModel):
    """Represents a complete workflow composed of multiple steps."""

    name: str
    start_step: Optional[WorkflowStep] = None

    # def __init__(self, name: str):
    #     """
    #     Initialize a Workflow object.

    #     Args:
    #         name: The name of the workflow.
    #     """
    #     super().__init__()
    #     self.name: str = name
    #     self.start_step: Optional[WorkflowStep] = None

    def set_start_step(self, step: WorkflowStep) -> None:
        """
        Set the starting step of the workflow.

        Args:
            step: The step to set as the starting step.
        """
        self.start_step = step

    def execute(self) -> None:
        """Execute the workflow from the start step."""
        if self.start_step:
            self._execute_step(self.start_step)
        else:
            raise ValueError("No start step defined for the workflow.")

    def _execute_step(self, step: WorkflowStep) -> None:
        """
        Execute a single step in the workflow.

        Args:
            step: The step to execute.
        """
        print(f"Executing step: {step.name}")
        if step.condition and not step.condition():
            print(f"Condition not met for step: {step.name}")
            return
        
        for next_step in step.next_steps:
            self._execute_step(next_step)

    def __repr__(self) -> str:
        """Return a string representation of the Workflow."""
        return f"Workflow(name='{self.name}')"
