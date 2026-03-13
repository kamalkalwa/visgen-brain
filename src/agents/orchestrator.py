from __future__ import annotations

import asyncio
import uuid
from datetime import datetime

from src.agents.blackboard import Blackboard
from src.agents.messages import AgentMessage, MessageBus, MessageType
from src.agents.registry import AgentRegistry
from src.agents.roles import AgentConfig, AgentRole
from src.agents.worker import WorkerAgent


class OrchestratorAgent:
    """Coordinates worker agents to accomplish complex tasks.

    Implements the orchestrator-worker pattern:
    1. Decompose task into subtasks
    2. Assign subtasks to best-fit worker agents
    3. Execute (parallel where possible, sequential where dependent)
    4. Synthesize results
    """

    def __init__(
        self,
        registry: AgentRegistry,
        message_bus: MessageBus,
        blackboard: Blackboard,
    ):
        self.registry = registry
        self.message_bus = message_bus
        self.blackboard = blackboard
        self._workers: dict[str, WorkerAgent] = {}

    async def execute(self, task: str, context: dict | None = None) -> dict:
        """Execute a complex task by coordinating worker agents."""
        context = context or {}
        correlation_id = str(uuid.uuid4())
        execution_id = str(uuid.uuid4())

        await self.blackboard.post(
            f"orchestrator/execution/{execution_id}",
            {
                "task": task,
                "status": "started",
                "started_at": datetime.utcnow().isoformat(),
            },
            "orchestrator",
        )

        try:
            # 1. Decompose into subtasks
            subtasks = await self._decompose_task(task, context)

            await self.blackboard.post(
                f"orchestrator/execution/{execution_id}/plan",
                {"subtasks": subtasks, "count": len(subtasks)},
                "orchestrator",
            )

            # 2. Assign agents
            assignments = self._assign_agents(subtasks)

            # 3. Execute plan
            results = await self._execute_plan(assignments, correlation_id)

            # 4. Synthesize results
            final_result = await self._synthesize(task, results)

            await self.blackboard.post(
                f"orchestrator/execution/{execution_id}",
                {
                    "task": task,
                    "status": "completed",
                    "completed_at": datetime.utcnow().isoformat(),
                    "result": final_result,
                },
                "orchestrator",
            )

            return final_result

        except Exception as exc:
            error_result = {
                "error": str(exc),
                "task": task,
                "status": "failed",
            }
            await self.blackboard.post(
                f"orchestrator/execution/{execution_id}",
                {
                    "task": task,
                    "status": "failed",
                    "error": str(exc),
                    "failed_at": datetime.utcnow().isoformat(),
                },
                "orchestrator",
            )
            return error_result

    async def _decompose_task(self, task: str, context: dict) -> list[dict]:
        """Break task into subtasks with dependencies.

        Uses heuristic decomposition: splits by sentences and assigns
        task types based on keyword analysis.
        """
        # Check if a planner worker is available for smarter decomposition
        planner_worker = self._find_worker_by_role(AgentRole.PLANNER)
        if planner_worker:
            result = await planner_worker.execute({
                "description": task,
                "context": context,
                "task_id": str(uuid.uuid4()),
                "requester": "orchestrator",
            })
            if "plan" in result:
                return result["plan"]

        # Fallback: heuristic decomposition
        subtasks = []
        sentences = [s.strip() for s in task.split(".") if s.strip()]

        if not sentences:
            sentences = [task]

        for i, sentence in enumerate(sentences):
            task_type = self._infer_task_type(sentence)
            subtask = {
                "id": f"subtask_{i + 1}",
                "description": sentence,
                "type": task_type,
                "dependencies": [],
                "priority": "high" if i == 0 else "medium",
            }

            # Heuristic: later tasks may depend on earlier ones
            if i > 0 and self._likely_dependent(sentence):
                subtask["dependencies"].append(f"subtask_{i}")

            subtasks.append(subtask)

        return subtasks

    @staticmethod
    def _infer_task_type(description: str) -> str:
        """Infer the type of task from its description."""
        desc_lower = description.lower()

        research_keywords = ["research", "find", "search", "look up", "gather", "investigate"]
        code_keywords = ["code", "implement", "write", "program", "develop", "function", "class", "fix", "debug"]
        browser_keywords = ["browse", "navigate", "web", "url", "scrape", "download", "website"]
        review_keywords = ["review", "check", "verify", "validate", "test", "quality", "approve"]
        plan_keywords = ["plan", "decompose", "break down", "organize", "structure", "design"]

        for keyword in plan_keywords:
            if keyword in desc_lower:
                return "planning"

        for keyword in code_keywords:
            if keyword in desc_lower:
                return "coding"

        for keyword in research_keywords:
            if keyword in desc_lower:
                return "research"

        for keyword in browser_keywords:
            if keyword in desc_lower:
                return "browsing"

        for keyword in review_keywords:
            if keyword in desc_lower:
                return "review"

        return "general"

    @staticmethod
    def _likely_dependent(description: str) -> bool:
        """Check if a subtask likely depends on a previous one."""
        dep_indicators = ["then", "after", "next", "finally", "based on", "using the", "with the"]
        desc_lower = description.lower()
        return any(indicator in desc_lower for indicator in dep_indicators)

    def _assign_agents(self, subtasks: list[dict]) -> list[tuple[dict, AgentConfig | None]]:
        """Match each subtask to best-fit agent."""
        assignments = []

        type_to_role = {
            "planning": AgentRole.PLANNER,
            "research": AgentRole.RESEARCHER,
            "coding": AgentRole.CODER,
            "browsing": AgentRole.BROWSER,
            "review": AgentRole.REVIEWER,
        }

        for subtask in subtasks:
            task_type = subtask.get("type", "general")
            agent = None

            # Try role-based matching first
            role = type_to_role.get(task_type)
            if role:
                candidates = self.registry.find_by_role(role)
                if candidates:
                    agent = candidates[0]

            # Fallback to best-fit search
            if agent is None:
                required_tools = subtask.get("required_tools", [])
                agent = self.registry.find_best_agent(
                    subtask["description"],
                    required_tools if required_tools else None,
                )

            assignments.append((subtask, agent))

        return assignments

    async def _execute_plan(
        self,
        assignments: list[tuple[dict, AgentConfig | None]],
        correlation_id: str = "",
    ) -> list[dict]:
        """Execute assignments respecting dependencies.

        Parallel execution for independent tasks, sequential for dependent ones.
        """
        results: dict[str, dict] = {}
        completed_ids: set[str] = set()
        pending = list(assignments)

        while pending:
            # Find tasks whose dependencies are all satisfied
            ready = []
            still_pending = []

            for subtask, agent_config in pending:
                deps = subtask.get("dependencies", [])
                if all(d in completed_ids for d in deps):
                    ready.append((subtask, agent_config))
                else:
                    still_pending.append((subtask, agent_config))

            if not ready:
                # No progress possible — break to avoid infinite loop
                for subtask, _ in still_pending:
                    results[subtask["id"]] = {
                        "error": "Unresolvable dependencies",
                        "task_id": subtask["id"],
                    }
                break

            # Execute ready tasks in parallel
            async def execute_one(subtask: dict, agent_config: AgentConfig | None) -> tuple[str, dict]:
                task_id = subtask["id"]
                task_payload = {
                    "task_id": task_id,
                    "description": subtask["description"],
                    "correlation_id": correlation_id,
                    "requester": "orchestrator",
                    "context": {
                        dep_id: results.get(dep_id, {})
                        for dep_id in subtask.get("dependencies", [])
                    },
                }

                if agent_config and agent_config.agent_id in self._workers:
                    worker = self._workers[agent_config.agent_id]
                    result = await worker.execute(task_payload)
                elif agent_config:
                    # Send via message bus and wait for result
                    await self.message_bus.send(
                        AgentMessage(
                            from_agent="orchestrator",
                            to_agent=agent_config.agent_id,
                            message_type=MessageType.TASK,
                            content=task_payload,
                            correlation_id=correlation_id,
                        )
                    )
                    try:
                        response = await self.message_bus.receive(
                            "orchestrator", timeout=agent_config.timeout
                        )
                        result = response.content
                    except asyncio.TimeoutError:
                        result = {"error": f"Agent {agent_config.agent_id} timed out", "task_id": task_id}
                else:
                    result = {
                        "error": "No suitable agent found",
                        "task_id": task_id,
                        "description": subtask["description"],
                    }

                return task_id, result

            coros = [execute_one(subtask, config) for subtask, config in ready]
            batch_results = await asyncio.gather(*coros, return_exceptions=True)

            for item in batch_results:
                if isinstance(item, Exception):
                    # Should not normally happen since execute_one handles errors
                    continue
                task_id, result = item
                results[task_id] = result
                completed_ids.add(task_id)

            pending = still_pending

        # Return results in original order
        ordered = []
        for subtask, _ in assignments:
            ordered.append(results.get(subtask["id"], {"error": "Not executed"}))
        return ordered

    async def _synthesize(self, task: str, results: list[dict]) -> dict:
        """Combine worker results into final output."""
        errors = [r for r in results if "error" in r]
        successes = [r for r in results if "error" not in r]

        status = "completed"
        if errors and not successes:
            status = "failed"
        elif errors:
            status = "partial"

        return {
            "task": task,
            "status": status,
            "results": results,
            "summary": {
                "total_subtasks": len(results),
                "successful": len(successes),
                "failed": len(errors),
            },
            "errors": [e.get("error") for e in errors] if errors else [],
        }

    def register_worker(self, worker: WorkerAgent):
        """Register a worker agent."""
        self._workers[worker.config.agent_id] = worker
        self.registry.register(worker.config)

    def _find_worker_by_role(self, role: AgentRole) -> WorkerAgent | None:
        """Find a registered worker with the given role."""
        for worker in self._workers.values():
            if worker.config.role == role:
                return worker
        return None

    async def get_status(self) -> dict:
        """Get orchestrator status including worker states."""
        worker_statuses = {}
        for agent_id, worker in self._workers.items():
            status_entry = await self.blackboard.read(f"worker/{agent_id}/status")
            worker_statuses[agent_id] = {
                "config": {
                    "name": worker.config.name,
                    "role": worker.config.role.value,
                },
                "status": status_entry or "unknown",
                "running": worker._running,
            }

        return {
            "registered_workers": len(self._workers),
            "workers": worker_statuses,
            "registry_agents": len(self.registry.list_agents()),
        }
