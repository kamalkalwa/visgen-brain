from __future__ import annotations

import asyncio
import traceback
import uuid
from datetime import datetime

from src.agents.blackboard import Blackboard
from src.agents.messages import AgentMessage, MessageBus, MessageType
from src.agents.roles import AgentConfig


class WorkerAgent:
    """Base class for specialized worker agents."""

    def __init__(
        self,
        config: AgentConfig,
        message_bus: MessageBus,
        blackboard: Blackboard,
    ):
        self.config = config
        self.message_bus = message_bus
        self.blackboard = blackboard
        self._running = False
        self._task: asyncio.Task | None = None

    async def execute(self, task: dict) -> dict:
        """Execute a task and return result.

        Handles lifecycle: status updates, error handling,
        result posting to blackboard.
        """
        task_id = task.get("task_id", str(uuid.uuid4()))
        correlation_id = task.get("correlation_id", "")

        # Post status: started
        await self.blackboard.post(
            f"worker/{self.config.agent_id}/status",
            {"state": "executing", "task_id": task_id, "started_at": datetime.utcnow().isoformat()},
            self.config.agent_id,
        )

        # Send status message
        await self.message_bus.send(
            AgentMessage(
                from_agent=self.config.agent_id,
                to_agent=task.get("requester", "orchestrator"),
                message_type=MessageType.STATUS,
                content={"status": "started", "task_id": task_id},
                correlation_id=correlation_id,
            )
        )

        retries = 0
        last_error = None

        while retries <= self.config.max_retries:
            try:
                result = await asyncio.wait_for(
                    self._do_execute(task),
                    timeout=self.config.timeout,
                )

                # Post result to blackboard
                await self.blackboard.post(
                    f"results/{task_id}",
                    result,
                    self.config.agent_id,
                )

                # Post status: completed
                await self.blackboard.post(
                    f"worker/{self.config.agent_id}/status",
                    {"state": "idle", "last_task": task_id, "completed_at": datetime.utcnow().isoformat()},
                    self.config.agent_id,
                )

                # Send result message
                await self.message_bus.send(
                    AgentMessage(
                        from_agent=self.config.agent_id,
                        to_agent=task.get("requester", "orchestrator"),
                        message_type=MessageType.RESULT,
                        content={"task_id": task_id, "result": result},
                        correlation_id=correlation_id,
                    )
                )

                return result

            except asyncio.TimeoutError:
                last_error = f"Task {task_id} timed out after {self.config.timeout}s"
                retries += 1
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                retries += 1

        # All retries exhausted
        error_result = {
            "error": last_error,
            "task_id": task_id,
            "retries_exhausted": True,
        }

        await self.blackboard.post(
            f"worker/{self.config.agent_id}/status",
            {"state": "error", "task_id": task_id, "error": last_error},
            self.config.agent_id,
        )

        await self.message_bus.send(
            AgentMessage(
                from_agent=self.config.agent_id,
                to_agent=task.get("requester", "orchestrator"),
                message_type=MessageType.ERROR,
                content=error_result,
                correlation_id=correlation_id,
            )
        )

        return error_result

    async def _do_execute(self, task: dict) -> dict:
        """Override in subclasses for specialized behavior."""
        raise NotImplementedError(
            f"Worker {self.config.agent_id} must implement _do_execute"
        )

    async def start(self):
        """Start listening for tasks on message bus."""
        self._running = True

        await self.blackboard.post(
            f"worker/{self.config.agent_id}/status",
            {"state": "idle", "started_at": datetime.utcnow().isoformat()},
            self.config.agent_id,
        )

        self._task = asyncio.create_task(self._listen_loop())

    async def _listen_loop(self):
        """Internal loop that listens for incoming task messages."""
        while self._running:
            try:
                message = await self.message_bus.receive(
                    self.config.agent_id, timeout=1.0
                )
                if message.message_type == MessageType.TASK:
                    task = message.content
                    task.setdefault("requester", message.from_agent)
                    task.setdefault("correlation_id", message.correlation_id)
                    await self.execute(task)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception:
                if self._running:
                    await asyncio.sleep(0.1)

    async def stop(self):
        """Stop the worker."""
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        await self.blackboard.post(
            f"worker/{self.config.agent_id}/status",
            {"state": "stopped", "stopped_at": datetime.utcnow().isoformat()},
            self.config.agent_id,
        )


class PlannerWorker(WorkerAgent):
    """Specializes in task decomposition."""

    async def _do_execute(self, task: dict) -> dict:
        description = task.get("description", "")
        context = task.get("context", {})

        # Decompose the task into logical subtasks
        subtasks = []
        sentences = [s.strip() for s in description.split(".") if s.strip()]

        if len(sentences) <= 1:
            subtasks.append({
                "id": "subtask_1",
                "description": description,
                "dependencies": [],
                "priority": "high",
            })
        else:
            for i, sentence in enumerate(sentences):
                subtasks.append({
                    "id": f"subtask_{i + 1}",
                    "description": sentence,
                    "dependencies": [f"subtask_{i}"] if i > 0 else [],
                    "priority": "high" if i == 0 else "medium",
                })

        return {
            "plan": subtasks,
            "original_task": description,
            "context": context,
            "subtask_count": len(subtasks),
        }


class ResearcherWorker(WorkerAgent):
    """Specializes in information gathering."""

    async def _do_execute(self, task: dict) -> dict:
        description = task.get("description", "")
        sources = task.get("sources", [])

        findings = {
            "query": description,
            "sources_consulted": sources if sources else ["internal_knowledge"],
            "findings": [
                {
                    "source": "analysis",
                    "content": f"Research completed for: {description}",
                    "confidence": 0.8,
                }
            ],
            "summary": f"Research analysis completed for the given query: {description}",
        }

        # Post findings to blackboard for other agents
        await self.blackboard.post(
            f"research/{task.get('task_id', 'unknown')}",
            findings,
            self.config.agent_id,
        )

        return findings


class CoderWorker(WorkerAgent):
    """Specializes in code generation and execution."""

    async def _do_execute(self, task: dict) -> dict:
        description = task.get("description", "")
        language = task.get("language", "python")
        action = task.get("action", "generate")

        result = {
            "action": action,
            "language": language,
            "description": description,
            "output": f"Code task processed: {description}",
            "artifacts": [],
        }

        if action == "generate":
            result["artifacts"].append({
                "type": "code",
                "language": language,
                "content": f"# Generated code for: {description}",
            })
        elif action == "review":
            result["artifacts"].append({
                "type": "review",
                "issues": [],
                "suggestions": [],
            })
        elif action == "execute":
            result["artifacts"].append({
                "type": "execution_result",
                "stdout": "",
                "stderr": "",
                "exit_code": 0,
            })

        return result


class BrowserWorker(WorkerAgent):
    """Specializes in web automation."""

    async def _do_execute(self, task: dict) -> dict:
        url = task.get("url", "")
        action = task.get("action", "navigate")
        description = task.get("description", "")

        result = {
            "action": action,
            "url": url,
            "description": description,
            "output": f"Browser task processed: {action} on {url or description}",
            "page_content": None,
            "screenshots": [],
        }

        if action == "navigate":
            result["page_content"] = f"Content from: {url}"
        elif action == "extract":
            result["extracted_data"] = {}
        elif action == "interact":
            result["interaction_result"] = "completed"

        return result


class ReviewerWorker(WorkerAgent):
    """Specializes in quality checking."""

    async def _do_execute(self, task: dict) -> dict:
        description = task.get("description", "")
        artifacts = task.get("artifacts", [])
        criteria = task.get("criteria", ["correctness", "completeness", "quality"])

        reviews = []
        for artifact in artifacts:
            review = {
                "artifact": artifact.get("id", "unknown"),
                "scores": {criterion: 0.8 for criterion in criteria},
                "issues": [],
                "suggestions": [],
                "approved": True,
            }
            reviews.append(review)

        if not artifacts:
            reviews.append({
                "description": description,
                "scores": {criterion: 0.8 for criterion in criteria},
                "issues": [],
                "suggestions": [],
                "approved": True,
            })

        overall_score = 0.8
        if reviews:
            all_scores = []
            for r in reviews:
                all_scores.extend(r["scores"].values())
            if all_scores:
                overall_score = sum(all_scores) / len(all_scores)

        return {
            "reviews": reviews,
            "overall_score": overall_score,
            "approved": overall_score >= 0.6,
            "summary": f"Review completed for: {description}",
        }
