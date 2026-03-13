"""Working memory management with context engineering.

Implements Manus-style context optimization:
1. Stable prompt prefixes for KV-cache efficiency
2. Self-editing core memory blocks (MemGPT-style)
3. Continuous plan rewriting to keep goals in recent attention
4. Observation masking for older tool outputs
5. Context compression when approaching token limits

Research basis:
- Manus: 93% context reduction via structured context engineering
- JetBrains NeurIPS 2025: observation masking matches LLM summarization
- MemGPT: self-editing memory via tool calls
"""
import json
import logging
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


# Rough token estimation: 1 token ≈ 4 characters for English text
def estimate_tokens(text: str) -> int:
    """Rough token count estimation."""
    return len(text) // 4


@dataclass
class CoreMemoryBlock:
    """A self-editing memory block that persists across the conversation.

    Inspired by MemGPT's core memory: the agent can read and edit these
    blocks to maintain persistent state within the context window.
    """
    label: str
    content: str
    max_tokens: int = 500
    updated_at: Optional[str] = None

    def update(self, new_content: str):
        """Update the block content."""
        if estimate_tokens(new_content) > self.max_tokens:
            # Truncate to fit
            max_chars = self.max_tokens * 4
            new_content = new_content[:max_chars] + "..."
        self.content = new_content
        self.updated_at = datetime.utcnow().isoformat()

    def to_string(self) -> str:
        return f"### {self.label}\n{self.content}"


@dataclass
class WorkingMemory:
    """Manages the LLM's context window for optimal performance.

    Structure (top to bottom, stable prefix first):
    1. System prompt (STABLE — never changes, maximizes KV-cache hits)
    2. Tool definitions (STABLE — fixed order)
    3. Core memory blocks (SEMI-STABLE — self-editing, rarely changes)
    4. Current plan/todo (REWRITTEN after each step)
    5. Compressed older context (SUMMARIZED)
    6. Recent turns (FULL DETAIL — last 2-3 turns)

    Usage:
        wm = WorkingMemory(system_prompt="You are an AI agent...", max_context_tokens=100000)
        wm.add_core_block("user_info", "Name: Alice, Role: Developer")
        wm.add_core_block("task_state", "Working on: file parser")
        wm.update_plan("1. [x] Read file\\n2. [ ] Parse content\\n3. [ ] Write output")
        wm.add_turn({"role": "user", "content": "Parse the CSV file"})
        wm.add_turn({"role": "assistant", "content": "I'll parse it now."})

        prompt = wm.build_prompt()  # Returns optimized message list
    """
    system_prompt: str = ""
    tool_definitions: str = ""
    max_context_tokens: int = 100_000
    max_recent_turns: int = 6  # Keep last N turns in full detail
    compression_threshold: float = 0.75  # Compress when context exceeds this % of max

    # Internal state
    core_blocks: Dict[str, CoreMemoryBlock] = field(default_factory=dict)
    current_plan: str = ""
    compressed_history: str = ""
    recent_turns: List[Dict[str, str]] = field(default_factory=list)
    all_turns: List[Dict[str, str]] = field(default_factory=list)

    # Metrics
    _compression_count: int = 0
    _total_turns: int = 0

    def add_core_block(self, label: str, content: str, max_tokens: int = 500):
        """Add or update a core memory block."""
        if label in self.core_blocks:
            self.core_blocks[label].update(content)
        else:
            self.core_blocks[label] = CoreMemoryBlock(
                label=label, content=content, max_tokens=max_tokens
            )
        logger.debug(f"Core memory block '{label}' updated")

    def get_core_block(self, label: str) -> Optional[str]:
        """Read a core memory block."""
        block = self.core_blocks.get(label)
        return block.content if block else None

    def update_plan(self, plan: str):
        """Update the current plan/todo list.

        This is the Manus trick: rewriting the plan after each step
        pushes the current goals into the model's recent attention window,
        preventing goal drift on long tasks.
        """
        self.current_plan = plan
        logger.debug(f"Plan updated ({estimate_tokens(plan)} tokens)")

    def add_turn(self, turn: Dict[str, str]):
        """Add a conversation turn (message from user or assistant)."""
        self._total_turns += 1
        self.all_turns.append(turn)
        self.recent_turns.append(turn)

        # Check if compression needed
        current_tokens = self._estimate_total_tokens()
        threshold = self.max_context_tokens * self.compression_threshold
        if current_tokens > threshold:
            self._compress_context()

    def mask_observation(self, turn: Dict[str, str]) -> Dict[str, str]:
        """Mask verbose tool outputs, keeping action details.

        JetBrains NeurIPS 2025: simple observation masking matches
        LLM summarization quality at much lower cost.
        """
        masked = dict(turn)
        content = masked.get("content", "")

        if len(content) > 800 and masked.get("role") in ("tool", "system"):
            # Keep first 200 and last 200 chars, mask the middle
            char_count = len(content)
            masked["content"] = (
                content[:200] +
                f"\n\n... [{char_count - 400} characters masked for context efficiency] ...\n\n" +
                content[-200:]
            )
            logger.debug(f"Masked observation: {char_count} -> {len(masked['content'])} chars")

        return masked

    def build_prompt(self) -> List[Dict[str, str]]:
        """Build the optimized prompt as a message list.

        Returns messages in optimal order for KV-cache efficiency:
        stable prefix -> semi-stable blocks -> dynamic content -> recent turns
        """
        messages = []

        # 1. System prompt (STABLE — maximizes KV-cache hits)
        system_parts = [self.system_prompt]

        # 2. Tool definitions (STABLE)
        if self.tool_definitions:
            system_parts.append(f"\n## Available Tools\n{self.tool_definitions}")

        # 3. Core memory blocks (SEMI-STABLE)
        if self.core_blocks:
            blocks_text = "\n## Core Memory\n"
            for block in self.core_blocks.values():
                blocks_text += block.to_string() + "\n\n"
            system_parts.append(blocks_text)

        # 4. Current plan (REWRITTEN each step)
        if self.current_plan:
            system_parts.append(f"\n## Current Plan\n{self.current_plan}")

        messages.append({
            "role": "system",
            "content": "\n".join(system_parts)
        })

        # 5. Compressed older context
        if self.compressed_history:
            messages.append({
                "role": "system",
                "content": f"## Earlier Context (Compressed)\n{self.compressed_history}"
            })

        # 6. Recent turns (FULL DETAIL)
        for turn in self.recent_turns[-self.max_recent_turns:]:
            messages.append(turn)

        return messages

    def _compress_context(self):
        """Compress older turns when approaching token limit.

        Strategy: Keep last max_recent_turns in full detail.
        Move older turns to compressed_history as summaries.
        Apply observation masking to tool outputs.
        """
        if len(self.recent_turns) <= self.max_recent_turns:
            return

        # Split into old (to compress) and recent (to keep)
        split_point = len(self.recent_turns) - self.max_recent_turns
        old_turns = self.recent_turns[:split_point]
        self.recent_turns = self.recent_turns[split_point:]

        # Build compressed summary of old turns
        compressed_parts = []
        if self.compressed_history:
            compressed_parts.append(self.compressed_history)

        for turn in old_turns:
            role = turn.get("role", "unknown")
            content = turn.get("content", "")

            if role == "tool" or (role == "system" and len(content) > 500):
                # Heavy masking for tool outputs
                summary = content[:150] + "..." if len(content) > 150 else content
                compressed_parts.append(f"[{role}]: {summary}")
            elif role == "assistant" and len(content) > 300:
                compressed_parts.append(f"[assistant]: {content[:300]}...")
            else:
                compressed_parts.append(f"[{role}]: {content}")

        self.compressed_history = "\n".join(compressed_parts)
        self._compression_count += 1
        logger.info(
            f"Context compressed (#{self._compression_count}): "
            f"{len(old_turns)} turns moved to compressed history"
        )

    def _estimate_total_tokens(self) -> int:
        """Estimate total tokens in the current context."""
        total = estimate_tokens(self.system_prompt)
        total += estimate_tokens(self.tool_definitions)
        for block in self.core_blocks.values():
            total += estimate_tokens(block.content) + 10  # header overhead
        total += estimate_tokens(self.current_plan)
        total += estimate_tokens(self.compressed_history)
        for turn in self.recent_turns:
            total += estimate_tokens(turn.get("content", "")) + 5  # role overhead
        return total

    def get_stats(self) -> Dict[str, Any]:
        """Get working memory statistics."""
        return {
            "total_turns": self._total_turns,
            "recent_turns": len(self.recent_turns),
            "core_blocks": len(self.core_blocks),
            "compression_count": self._compression_count,
            "estimated_tokens": self._estimate_total_tokens(),
            "max_tokens": self.max_context_tokens,
            "utilization_pct": round(
                self._estimate_total_tokens() / self.max_context_tokens * 100, 1
            ),
            "has_plan": bool(self.current_plan),
            "has_compressed_history": bool(self.compressed_history),
        }

    def clear(self):
        """Reset working memory."""
        self.core_blocks.clear()
        self.current_plan = ""
        self.compressed_history = ""
        self.recent_turns.clear()
        self.all_turns.clear()
        self._compression_count = 0
        self._total_turns = 0
