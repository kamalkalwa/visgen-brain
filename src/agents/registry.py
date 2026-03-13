from __future__ import annotations

from src.agents.roles import AgentConfig, AgentRole


class AgentRegistry:
    """Discovers and manages available agents."""

    def __init__(self):
        self._agents: dict[str, AgentConfig] = {}

    def register(self, config: AgentConfig):
        """Register an agent configuration."""
        self._agents[config.agent_id] = config

    def unregister(self, agent_id: str):
        """Remove an agent from registry."""
        self._agents.pop(agent_id, None)

    def get(self, agent_id: str) -> AgentConfig:
        """Get agent by ID."""
        if agent_id not in self._agents:
            raise KeyError(f"Agent '{agent_id}' not found in registry")
        return self._agents[agent_id]

    def find_by_role(self, role: AgentRole) -> list[AgentConfig]:
        """Find all agents with a given role."""
        return [c for c in self._agents.values() if c.role == role]

    def find_best_agent(
        self, task_description: str, required_tools: list[str] | None = None
    ) -> AgentConfig | None:
        """Match task to most suitable agent based on role, tools, and specialization.

        Uses keyword matching on task description against role names and specializations.
        Returns None if no agents are registered.
        """
        if not self._agents:
            return None

        task_lower = task_description.lower()
        best_agent: AgentConfig | None = None
        best_score = -1

        for config in self._agents.values():
            score = 0

            # Role name match
            if config.role.value in task_lower:
                score += 10

            # Specialization keyword match
            if config.capabilities.specialization:
                spec_words = config.capabilities.specialization.lower().split()
                for word in spec_words:
                    if len(word) > 2 and word in task_lower:
                        score += 5

            # Tool coverage
            if required_tools:
                available = set(config.capabilities.tools)
                matched = sum(1 for t in required_tools if t in available)
                if matched == len(required_tools):
                    score += 20
                else:
                    score += matched * 3

            # Agent name match
            if config.name.lower() in task_lower:
                score += 3

            if score > best_score:
                best_score = score
                best_agent = config

        return best_agent

    def list_agents(self) -> list[AgentConfig]:
        """List all registered agents."""
        return list(self._agents.values())
