"""Module for defining and managing Agent entities in the system."""

from __future__ import annotations

from typing import List, Dict, Optional, TYPE_CHECKING
from enum import Enum
from .base_model import BaseModel
from pydantic import Field
from integration.module_orchestrator import ModuleOrchestrator

if TYPE_CHECKING:
    from .task import Task
    from integration.module_orchestrator import ModuleOrchestrator
    from .skill import Skill, Knowledge, Role

class PersonalityTrait(Enum):
    """Enumeration of personality traits for an agent."""
    OPENNESS = "Openness"
    CONSCIENTIOUSNESS = "Conscientiousness"
    EXTRAVERSION = "Extraversion"
    AGREEABLENESS = "Agreeableness"
    NEUROTICISM = "Neuroticism"


class Agent(BaseModel):
    """
    Represents an agent in the system with various attributes and capabilities.

    This class encapsulates the properties and behaviors of an agent, including
    their skills, knowledge, personality traits, and task management.
    """

    _name: Optional[str] = Field(default=None)  # Define as a field
    _role: Optional[str] = Field(default=None)  # Changed from Optional['Role'] to Optional[str]
    skills: List[str] = Field(default_factory=list)  # Changed from List['Skill'] to List[str]
    knowledge: List[str] = Field(default_factory=list)  # Changed from List['Knowledge'] to List[str]
    current_tasks: List[str] = Field(default_factory=list)  # Changed from List['Task'] to List[str]
    completed_tasks: List[str] = Field(default_factory=list)  # Changed from List['Task'] to List[str]
    personality: Dict[PersonalityTrait, float] = Field(default_factory=lambda: {trait: 0.5 for trait in PersonalityTrait})
    _cognitive_load: float = 0.0
    _fatigue: float = 0.0
    _orchestrator: ModuleOrchestrator = ModuleOrchestrator()  # Define as a field


    # def __init__(self, name: str, role: Optional[Role] = None, *args: Any, **kwargs: Any) -> None:
    #     """
    #     Initialize an Agent object.

    #     Args:
    #         name: The name of the agent.
    #         role: The initial role of the agent, if any.

    #     Raises:
    #         ValueError: If name is empty.
    #     """
    #     from .task import Task
    #     if not name:
    #         raise ValueError("Agent name cannot be empty")
    #     super().__init__()
    #     self._name: str = name
    #     self._role: Optional[Role] = role
    #     self.skills: List[Skill] = []
    #     self.knowledge: List[Knowledge] = []
    #     self.personality: Dict[PersonalityTrait, float] = {
    #         trait: 0.5 for trait in PersonalityTrait
    #     }
    #     self.current_tasks: List[Task] = []
    #     self.completed_tasks: List[Task] = []
    #     self._cognitive_load: float = 0.0
    #     self._fatigue: float = 0.0
    #     self._orchestrator: Optional[ModuleOrchestrator] = None  # Do not instantiate here

    @property
    def orchestrator(self) -> ModuleOrchestrator:
        """Lazily instantiate and return the ModuleOrchestrator."""
        if self._orchestrator is None:
            from integration.module_orchestrator import ModuleOrchestrator  # Import here
            self._orchestrator = ModuleOrchestrator()
        return self._orchestrator
        
    @property
    def name(self) -> str:
        """Get the agent's name."""
        return self._name

    @property
    def role(self) -> Optional[Role]:
        """Get the agent's current role."""
        return self._role

    @role.setter
    def role(self, new_role: Role) -> None:
        """
        Set the agent's role.

        Args:
            new_role: The new role to assign to the agent.
        """
        self._role = new_role

    @property
    def cognitive_load(self) -> float:
        """Get the agent's current cognitive load."""
        return self._cognitive_load

    @property
    def fatigue(self) -> float:
        """Get the agent's current fatigue level."""
        return self._fatigue

    def assign_task(self, task: 'Task') -> None:
        """
        Assign a task to the agent.

        Args:
            task: The task to be assigned.
        """
        self.current_tasks.append(task)

    async def process_task(self, task: TaskInput, context: Dict[str, Any] = {}) -> Dict[str, Any]:
        """Process a task using the ModuleOrchestrator."""
        return await self.orchestrator.process_task(task, context)

    def complete_task(self, task: 'Task') -> None:
        """
        Mark a task as completed and move it to the completed tasks list.

        Args:
            task: The task to be marked as completed.

        Raises:
            ValueError: If the task is not in the current tasks list.
        """
        if task not in self.current_tasks:
            raise ValueError("Task not found in current tasks")
        self.current_tasks.remove(task)
        self.completed_tasks.append(task)

    def add_skill(self, skill: Skill) -> None:
        """
        Add a skill to the agent's skill set.

        Args:
            skill: The skill to be added.
        """
        self.skills.append(skill)

    def add_knowledge(self, knowledge: Knowledge) -> None:
        """
        Add a piece of knowledge to the agent's knowledge base.

        Args:
            knowledge: The knowledge to be added.
        """
        self.knowledge.append(knowledge)

    def update_cognitive_load(self, load: float) -> None:
        """
        Update the agent's cognitive load.

        Args:
            load: The new cognitive load value (0.0 to 1.0).

        Raises:
            ValueError: If the load is not between 0.0 and 1.0.
        """
        if not 0.0 <= load <= 1.0:
            raise ValueError("Cognitive load must be between 0.0 and 1.0")
        self._cognitive_load = load

    def update_fatigue(self, fatigue: float) -> None:
        """
        Update the agent's fatigue level.

        Args:
            fatigue: The new fatigue value (0.0 to 1.0).

        Raises:
            ValueError: If the fatigue is not between 0.0 and 1.0.
        """
        if not 0.0 <= fatigue <= 1.0:
            raise ValueError("Fatigue must be between 0.0 and 1.0")
        self._fatigue = fatigue

    def __repr__(self) -> str:
        """Return a string representation of the Agent for debugging."""
        return (f"Agent(name={self.name}, role={self.role}, "
                f"tasks={len(self.current_tasks)})")

    def __eq__(self, other: object) -> bool:
        """
        Check if two Agent objects are equal.

        Args:
            other: The object to compare with.

        Returns:
            bool: True if the objects are equal, False otherwise.
        """
        from .agent import Agent
        if not isinstance(other, Agent):
            return NotImplemented
        return self.name == other.name and self.role == other.role
