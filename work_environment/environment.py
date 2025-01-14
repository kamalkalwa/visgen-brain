# work/environment.py

from __future__ import annotations

from typing import List, Dict, Any, Optional
from collections import deque
from datetime import timedelta

from .organization import Organization
from .agent import Agent
from .project import Project
from .task import Task, TaskStatus, TaskPriority
from .work import Work
from .workflow import Workflow
from .meeting import Meeting
from .goal import Goal
from .resource import Resource
from .stakeholder import Stakeholder, Decision
from .events import EventManager, Event
from .base_model import BaseModel
from .skill import Skill
# from .control import ControlledMixin, system_controller


class Environment(BaseModel):
    """Represents the simulation environment containing all entities and their interactions."""

    name: str = ""  # Assign the name parameter
    organizations: List[Organization] = []
    agents: List['Agent'] = []
    projects: List['Project'] = []
    tasks: List['Task'] = []
    task_queue: deque['Task'] = deque()
    works: List['Work'] = []
    workflows: List['Workflow'] = []
    meetings: List['Meeting'] = []
    goals: List['Goal'] = []
    resources: List['Resource'] = []
    stakeholders: List['Stakeholder'] = []
    decisions: List['Decision'] = []
    event_manager: EventManager = EventManager()

    # def __init__(self, name: str, *args: Any, **kwargs: Any) -> None:
    #     """
    #     Initialize the Environment.

    #     Args:
    #         name: The name of the environment.
    #     """
    #     super().__init__(*args, **kwargs)  # Call the parent class's __init__ first
    #     # ControlledMixin.__init__(self)  # Then initialize ControlledMixin
    #     # self.name: str = name  # Assign the name parameter
    #     # self.organizations: List[Organization] = []
    #     # self.agents: List[Agent] = []
    #     # self.projects: List[Project] = []
    #     # self.tasks: List[Task] = []
    #     # self.task_queue: deque[Task] = deque()
    #     # self.works: List[Work] = []
    #     # self.workflows: List[Workflow] = []
    #     # self.meetings: List[Meeting] = []
    #     # self.goals: List[Goal] = []
    #     # self.resources: List[Resource] = []
    #     # self.stakeholders: List[Stakeholder] = []
    #     # self.decisions: List[Decision] = []
    #     # self.event_manager: EventManager = EventManager()

    def add_organization(self, organization: Organization) -> None:
        """Add an organization to the environment."""
        self.organizations.append(organization)

    def add_agent(self, agent: 'Agent') -> None:
        """Add an agent to the environment."""
        self.agents.append(agent)

    def add_project(self, project: 'Project') -> None:
        """Add a project to the environment."""
        self.projects.append(project)

    def add_task(self, task: 'Task') -> None:
        """Add a task to the environment and task queue."""
        self.tasks.append(task)
        self.task_queue.append(task)

    def add_work(self, work: 'Work') -> None:
        """Add a work item to the environment."""
        self.works.append(work)

    def add_workflow(self, workflow: 'Workflow') -> None:
        """Add a workflow to the environment."""
        self.workflows.append(workflow)

    def add_meeting(self, meeting: 'Meeting') -> None:
        """Add a meeting to the environment."""
        self.meetings.append(meeting)

    def add_goal(self, goal: 'Goal') -> None:
        """Add a goal to the environment."""
        self.goals.append(goal)

    def add_resource(self, resource: 'Resource') -> None:
        """Add a resource to the environment."""
        self.resources.append(resource)

    def add_stakeholder(self, stakeholder: 'Stakeholder') -> None:
        """Add a stakeholder to the environment."""
        self.stakeholders.append(stakeholder)

    def add_decision(self, decision: 'Decision') -> None:
        """Add a decision to the environment."""
        self.decisions.append(decision)

    def get_organization_by_name(self, name: str) -> Optional['Organization']:
        """Get an organization by its name."""
        return next((org for org in self.organizations if org.name == name), None)

    def get_agent_by_name(self, name: str) -> Optional['Agent']:
        """Get an agent by their name."""
        return next((agent for agent in self.agents if agent.name == name), None)

    def get_project_by_name(self, name: str) -> Optional['Project']:
        """Get a project by its name."""
        return next((project for project in self.projects if project.name == name), None)

    def get_task_by_id(self, task_id: str) -> Optional['Task']:
        """Get a task by its ID."""
        return next((task for task in self.tasks if task.id == task_id), None)

    def get_work_by_name(self, name: str) -> Optional['Work']:
        """Get a work item by its name."""
        return next((work for work in self.works if work.name == name), None)

    def get_workflow_by_name(self, name: str) -> Optional['Workflow']:
        """Get a workflow by its name."""
        return next((workflow for workflow in self.workflows if workflow.name == name), None)

    def get_meeting_by_title(self, title: str) -> Optional['Meeting']:
        """Get a meeting by its title."""
        return next((meeting for meeting in self.meetings if meeting.title == title), None)

    def get_goal_by_name(self, name: str) -> Optional['Goal']:
        """Get a goal by its name."""
        return next((goal for goal in self.goals if goal.name == name), None)

    def get_resource_by_name(self, name: str) -> Optional['Resource']:
        """Get a resource by its name."""
        return next((resource for resource in self.resources if resource.name == name), None)

    def get_stakeholder_by_name(self, name: str) -> Optional['Stakeholder']:
        """Get a stakeholder by their name."""
        return next((stakeholder for stakeholder in self.stakeholders if stakeholder.name == name), None)

    def get_decision_by_title(self, title: str) -> Optional['Decision']:
        """Get a decision by its title."""
        return next((decision for decision in self.decisions if decision.title == title), None)

    def assign_task(self, task: Task, agent: 'Agent') -> None:
        """
        Assign a task to an agent.

        Args:
            task: The task to be assigned.
            agent: The agent to whom the task will be assigned.
        """
        if task in self.task_queue:
            self.task_queue.remove(task)
        agent.assign_task(task)
        task.assigned_to = agent.id
        task.update_status(TaskStatus.IN_PROGRESS)
        self.event_manager.add_event(Event("task_assigned", task.id, {"agent": agent.id}))

    def agent_pick_task(self, agent: 'Agent') -> Optional['Task']:
        """
        Allow an agent to pick a task from the task queue.

        Args:
            agent: The agent picking the task.

        Returns:
            The picked task, if any.
        """
        for task in self.task_queue:
            if self.agent_can_perform_task(agent, task):
                self.assign_task(task, agent)
                return task
        return None

    def agent_can_perform_task(self, agent: 'Agent', task: 'Task') -> bool:
        """
        Check if an agent can perform a given task.

        Args:
            agent: The agent to check.
            task: The task to be performed.

        Returns:
            True if the agent can perform the task, False otherwise.
        """
        required_skills = task.required_skills if hasattr(task, 'required_skills') else []
        return all(self.agent_has_skill(agent, skill) for skill in required_skills)

    def agent_has_skill(self, agent: 'Agent', required_skill: 'Skill') -> bool:
        """
        Check if an agent has a required skill.

        Args:
            agent: The agent to check.
            required_skill: The required skill.

        Returns:
            True if the agent has the required skill, False otherwise.
        """
        return any(skill.name == required_skill.name and skill.level >= required_skill.level for skill in agent.skills)

    def generate_report(self) -> Dict[str, Any]:
        """
        Generate a report of the current state of the environment.

        Returns:
            A dictionary containing the report data.
        """
        return {
            "organizations": len(self.organizations),
            "agents": len(self.agents),
            "projects": len(self.projects),
            "tasks": {
                "total": len(self.tasks),
                "queued": len(self.task_queue),
                "in_progress": sum(1 for task in self.tasks if task.status == TaskStatus.IN_PROGRESS),
                "completed": sum(1 for task in self.tasks if task.status == TaskStatus.COMPLETED),
            },
            "works": len(self.works),
            "workflows": len(self.workflows),
            "meetings": len(self.meetings),
            "goals": len(self.goals),
            "resources": len(self.resources),
            "stakeholders": len(self.stakeholders),
            "decisions": len(self.decisions),
        }

    async def simulate(self, duration: int) -> None:
        """
        Simulate the environment for a given duration.

        Args:
            duration: The number of steps to simulate.
        """
        for step in range(duration):
            # Assign tasks to available agents
            for agent in self.agents:
                if not agent.current_tasks:
                    task = self.agent_pick_task(agent)
                    if task:
                        print(f"Step {step}: Agent {agent.name} picked up task: {task.description}")
                        agent.assign_task(task)

            # Simulate agent actions
            for agent in self.agents:
                for task in agent.current_tasks:
                    # Simulate work on task
                    # task.update_time_spent(timedelta(hours=1))  # Assume 1 hour of work per step
                    # if task.actual_time >= task.estimated_time:
                    await agent.process_task(task)
                    agent.complete_task(task)
                    task.update_status(TaskStatus.COMPLETED)
                    print(f"Step {step}: Agent {agent.name} completed task: {task.description}")

            # Update project status
            for project in self.projects:
                project.update_status("In Progress")  # Simplified status update

            # Generate events
            event = Event("simulation_step", self.id, {"step": step})
            self.event_manager.add_event(event)
            
    # def setup_sample_environment(self) -> None:
    #     """Set up a sample environment with predefined entities."""
    #     # Create and add an organization
    #     org = Organization("TechCorp")
    #     self.add_organization(org)

    #     # Create and add agents with skills
    #     agent1 = Agent("John Doe")
    #     agent1.add_skill(Skill("programming", 8))
    #     agent1.add_skill(Skill("project management", 6))
    #     self.add_agent(agent1)

    #     agent2 = Agent("Jane Smith")
    #     agent2.add_skill(Skill("data analysis", 9))
    #     agent2.add_skill(Skill("machine learning", 7))
    #     self.add_agent(agent2)


    #     # Create and add a project
    #     project = Project("AI Assistant", "Develop an AI-powered assistant")
    #     self.add_project(project)

    #     # Create and add tasks
    #     task1 = Task("Design system architecture", "planning", TaskPriority.HIGH)
    #     task1.estimated_time = timedelta(hours=10)
    #     task1.required_skills = [Skill("programming", 7)]
    #     self.add_task(task1)

    #     task1 = Task("Find time in san francisco", "planning", TaskPriority.HIGH)
    #     task1.estimated_time = timedelta(hours=10)
    #     task1.required_skills = [Skill("programming", 7)]
    #     self.add_task(task1)

    #     task2 = Task("Implement core functionality", "development", TaskPriority.MEDIUM)
    #     task2.estimated_time = timedelta(hours=20)
    #     task2.required_skills = [Skill("programming", 8)]
    #     self.add_task(task2)

    #     # Add more sample data as needed
    #     task2.estimated_time = timedelta(hours=20)
    #     task2.required_skills = [Skill("programming", 8)]
    #     self.add_task(task2)

    def setup_sample_environment(self) -> None:
        """Set up a sample environment with predefined entities."""
        # Create and add an organization
        org = Organization(name="TechCorp")
        self.add_organization(org)

        # Create and add agents with skills
        agent1 = Agent(_name="John Doe")  # Correctly instantiate Agent
        agent1.add_skill(Skill(name="programming", level=8))  # Correctly instantiate Skill
        agent1.add_skill(Skill(name="project management", level=6))
        self.add_agent(agent1)

        agent2 = Agent(_name="Jane Smith")  # Correctly instantiate Agent
        agent2.add_skill(Skill(name="data analysis", level=9))  # Correctly instantiate Skill
        agent2.add_skill(Skill(name="machine learning", level=7))
        self.add_agent(agent2)

        # Create and add a project
        project = Project(name="AI Assistant", description="Develop an AI-powered assistant")  # Correctly instantiate Project
        self.add_project(project)

        # Create and add tasks using TaskInput schema
        task1_input = Task(
            description="write a summary of Andrej karpathy youtube video makemore part 1 and part 2 and his github repo of micrograd",
            type="planning",
            status=TaskStatus.PENDING,
            task_type="design",
            priority=TaskPriority.HIGH,  # Use TaskPriority.MEDIUM
            assigned_to=None,  # Assign to an agent if needed
            deadline=None,  # Set a due date if needed
            estimated_time=timedelta(hours=10),  # Estimated time in hours
            actual_time=timedelta(hours=0),
            # required_skills=["programming"],
            # created_at=datetime.utcnow(),
            # updated_at=None,
            dependencies=set(),
            tags=["design"],
            recurrence_pattern=None,
            complexity=3,
            context={},
            metadata={}
        )
        self.add_task(task1_input)

        # task2_input = Task(
        #     description="Find time in San Francisco",
        #     type="planning",
        #     status=TaskStatus.PENDING,
        #     task_type="scheduling",
        #     priority=TaskPriority.HIGH,  # Use TaskPriority.MEDIUM
        #     assigned_to=None,
        #     deadline=None,
        #     estimated_time=timedelta(hours=10),
        #     actual_time=timedelta(hours=0),
        #     # required_skills=["programming"],
        #     # created_at=datetime.utcnow(),
        #     # updated_at=None,
        #     dependencies=set(),
        #     tags=["scheduling", "planning"],
        #     recurrence_pattern=None,
        #     complexity=2,
        #     context={},
        #     metadata={}
        # )
        # self.add_task(task2_input)

        # task3_input = Task(
        #     description="Find me a good mouse on amazon.in",
        #     type="development",
        #     status=TaskStatus.PENDING,
        #     task_type="development",
        #     priority=TaskPriority.MEDIUM,  # Use TaskPriority.MEDIUM
        #     assigned_to=None,
        #     deadline=None,
        #     estimated_time=timedelta(hours=20),
        #     actual_time=timedelta(hours=0),
        #     # required_skills=["programming"],
        #     # created_at=datetime.utcnow(),
        #     # updated_at=None,
        #     dependencies=set(),
        #     tags=["development", "core"],
        #     recurrence_pattern=None,
        #     complexity=4,
        #     context={},
        #     metadata={}
        # )
        # self.add_task(task3_input)

        # Add more sample data as needed

    async def run_simulation(self, duration: int) -> None:
        """Run the simulation for a specified duration."""
        await self.simulate(duration)  # Call the existing simulate method

    def __repr__(self) -> str:
        """Return a string representation of the Environment."""
        return f"Environment(name={self.name}, organizations={len(self.organizations)}, agents={len(self.agents)})"

