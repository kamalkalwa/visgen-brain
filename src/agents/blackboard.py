from __future__ import annotations

import asyncio
import fnmatch
from datetime import datetime
from typing import Any, Callable

from pydantic import BaseModel


class BlackboardEntry(BaseModel):
    key: str
    value: Any
    agent_id: str
    timestamp: datetime
    version: int = 1


class Blackboard:
    """Shared knowledge base for agent coordination.

    Agents post findings, intermediate results, and shared state here.
    Other agents can read and subscribe to updates.
    """

    def __init__(self):
        self._entries: dict[str, BlackboardEntry] = {}
        self._subscribers: dict[str, list[Callable]] = {}
        self._lock: asyncio.Lock = asyncio.Lock()

    async def post(self, key: str, value: Any, agent_id: str):
        """Post or update a value on the blackboard."""
        async with self._lock:
            existing = self._entries.get(key)
            version = (existing.version + 1) if existing else 1
            entry = BlackboardEntry(
                key=key,
                value=value,
                agent_id=agent_id,
                timestamp=datetime.utcnow(),
                version=version,
            )
            self._entries[key] = entry

        # Notify matching subscribers outside the lock
        for pattern, callbacks in self._subscribers.items():
            if fnmatch.fnmatch(key, pattern):
                for callback in callbacks:
                    try:
                        result = callback(entry)
                        if asyncio.iscoroutine(result):
                            await result
                    except Exception:
                        pass

    async def read(self, key: str) -> Any:
        """Read a value from the blackboard."""
        async with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            return entry.value

    async def read_entry(self, key: str) -> BlackboardEntry | None:
        """Read full entry with metadata."""
        async with self._lock:
            return self._entries.get(key)

    async def delete(self, key: str):
        """Remove an entry."""
        async with self._lock:
            self._entries.pop(key, None)

    async def subscribe(self, pattern: str, callback: Callable):
        """Subscribe to updates matching a key pattern (supports * glob)."""
        if pattern not in self._subscribers:
            self._subscribers[pattern] = []
        self._subscribers[pattern].append(callback)

    async def list_keys(self, prefix: str = "") -> list[str]:
        """List all keys, optionally filtered by prefix."""
        async with self._lock:
            if not prefix:
                return list(self._entries.keys())
            return [k for k in self._entries if k.startswith(prefix)]

    async def get_snapshot(self) -> dict[str, Any]:
        """Get full blackboard state snapshot."""
        async with self._lock:
            return {k: v.value for k, v in self._entries.items()}
