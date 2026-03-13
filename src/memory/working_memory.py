"""Working memory for active context management."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime


@dataclass
class CoreMemoryBlock:
    """A named block of core memory that can be edited."""
    name: str
    content: str = ""
    max_length: int = 2000
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def edit(self, old_text: str, new_text: str) -> bool:
        """Replace old_text with new_text in content. Returns True if successful."""
        if old_text not in self.content:
            return False
        self.content = self.content.replace(old_text, new_text, 1)
        self.updated_at = datetime.utcnow()
        return True

    def append(self, text: str) -> bool:
        """Append text to content. Returns True if within max_length."""
        new_content = self.content + text
        if len(new_content) > self.max_length:
            return False
        self.content = new_content
        self.updated_at = datetime.utcnow()
        return True

    def replace(self, new_content: str) -> bool:
        """Replace entire content. Returns True if within max_length."""
        if len(new_content) > self.max_length:
            return False
        self.content = new_content
        self.updated_at = datetime.utcnow()
        return True


@dataclass
class Message:
    """A message in the conversation history."""
    role: str
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


class WorkingMemory:
    """
    Working memory manages the active conversation context.

    Features:
    - Message history with role tracking
    - Context compression when limit exceeded
    - Core memory blocks for persistent key info
    """

    def __init__(self, max_messages: int = 50, max_tokens_estimate: int = 8000):
        self.max_messages = max_messages
        self.max_tokens_estimate = max_tokens_estimate
        self._messages: List[Message] = []
        self._core_blocks: Dict[str, CoreMemoryBlock] = {}
        self._token_count_estimate: int = 0

    def add_message(self, role: str, content: str, metadata: Optional[Dict[str, Any]] = None) -> Message:
        """Add a message to working memory."""
        msg = Message(role=role, content=content, metadata=metadata or {})
        self._messages.append(msg)
        # Rough token estimate: ~4 chars per token
        self._token_count_estimate += len(content) // 4

        if self._should_compress():
            self._compress()

        return msg

    def get_messages(self, limit: Optional[int] = None) -> List[Message]:
        """Get recent messages, optionally limited."""
        if limit is not None:
            return self._messages[-limit:]
        return list(self._messages)

    def get_context_string(self) -> str:
        """Get all messages as a formatted string."""
        parts = []
        for msg in self._messages:
            parts.append(f"{msg.role}: {msg.content}")
        return "\n".join(parts)

    def add_core_block(self, name: str, content: str = "", max_length: int = 2000) -> CoreMemoryBlock:
        """Create or update a core memory block."""
        block = CoreMemoryBlock(name=name, content=content, max_length=max_length)
        self._core_blocks[name] = block
        return block

    def get_core_block(self, name: str) -> Optional[CoreMemoryBlock]:
        """Get a core memory block by name."""
        return self._core_blocks.get(name)

    @property
    def message_count(self) -> int:
        return len(self._messages)

    @property
    def token_estimate(self) -> int:
        return self._token_count_estimate

    def _should_compress(self) -> bool:
        """Check if compression is needed."""
        return (len(self._messages) > self.max_messages or
                self._token_count_estimate > self.max_tokens_estimate)

    def _compress(self):
        """Compress working memory by removing older messages, keeping system and recent."""
        # Keep first message (often system) and recent half
        keep_count = self.max_messages // 2
        if len(self._messages) > keep_count + 1:
            system_msgs = [m for m in self._messages if m.role == "system"]
            recent = self._messages[-keep_count:]
            self._messages = system_msgs + [m for m in recent if m.role != "system"]
            # Recalculate token estimate
            self._token_count_estimate = sum(len(m.content) // 4 for m in self._messages)

    def clear(self):
        """Clear all messages but keep core blocks."""
        self._messages.clear()
        self._token_count_estimate = 0
