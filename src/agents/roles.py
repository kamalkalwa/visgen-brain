from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class AgentRole(Enum):
    PLANNER = "planner"
    RESEARCHER = "researcher"
    CODER = "coder"
    BROWSER = "browser"
    REVIEWER = "reviewer"
    ORCHESTRATOR = "orchestrator"


class AgentCapability(BaseModel):
    tools: list[str] = []
    max_concurrent_tasks: int = 1
    model_preference: str = ""
    specialization: str = ""


class AgentConfig(BaseModel):
    agent_id: str
    name: str
    role: AgentRole
    capabilities: AgentCapability
    system_prompt: str = ""
    max_retries: int = 3
    timeout: int = 300
