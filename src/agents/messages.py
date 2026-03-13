from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from enum import Enum
from typing import Callable

from pydantic import BaseModel


class MessageType(Enum):
    TASK = "task"
    RESULT = "result"
    QUESTION = "question"
    FEEDBACK = "feedback"
    STATUS = "status"
    ERROR = "error"


class AgentMessage(BaseModel):
    id: str = ""
    from_agent: str
    to_agent: str
    message_type: MessageType
    content: dict
    metadata: dict = {}
    timestamp: datetime = None
    correlation_id: str = ""

    def __init__(self, **kwargs):
        if not kwargs.get("id"):
            kwargs["id"] = str(uuid.uuid4())
        if kwargs.get("timestamp") is None:
            kwargs["timestamp"] = datetime.utcnow()
        super().__init__(**kwargs)


class MessageBus:
    """In-process message bus for agent communication."""

    def __init__(self):
        self._queues: dict[str, asyncio.Queue] = {}
        self._subscribers: dict[str, list[Callable]] = {}
        self._history: list[AgentMessage] = []

    def _ensure_queue(self, agent_id: str) -> asyncio.Queue:
        """Get or create a queue for the given agent."""
        if agent_id not in self._queues:
            self._queues[agent_id] = asyncio.Queue()
        return self._queues[agent_id]

    async def send(self, message: AgentMessage):
        """Send message to target agent's queue."""
        queue = self._ensure_queue(message.to_agent)
        await queue.put(message)
        self._history.append(message)

        # Notify subscribers
        callbacks = self._subscribers.get(message.to_agent, [])
        for callback in callbacks:
            try:
                result = callback(message)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass

    async def receive(self, agent_id: str, timeout: float = None) -> AgentMessage:
        """Receive next message for an agent."""
        queue = self._ensure_queue(agent_id)
        if timeout is not None:
            return await asyncio.wait_for(queue.get(), timeout=timeout)
        return await queue.get()

    def subscribe(self, agent_id: str, callback: Callable):
        """Subscribe to messages for an agent."""
        if agent_id not in self._subscribers:
            self._subscribers[agent_id] = []
        self._subscribers[agent_id].append(callback)

    def get_history(self, correlation_id: str = None) -> list[AgentMessage]:
        """Get message history, optionally filtered by correlation."""
        if correlation_id is None:
            return list(self._history)
        return [m for m in self._history if m.correlation_id == correlation_id]
