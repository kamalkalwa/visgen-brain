"""Memory Manager — unified interface to all memory layers.

Orchestrates working memory, episodic memory, and semantic memory
to provide a single API for the agent to store and recall information.
"""
import logging
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class MemoryRecall:
    """Results from a cross-layer memory recall."""
    episodic: List[Any] = field(default_factory=list)
    semantic: List[Any] = field(default_factory=list)
    relevance_scores: Dict[str, float] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return not self.episodic and not self.semantic

    def to_context_string(self, max_tokens: int = 2000) -> str:
        """Format recall results as context for the LLM."""
        parts = []

        if self.episodic:
            parts.append("## Relevant Past Experiences")
            for ep in self.episodic[:3]:
                task = getattr(ep, 'task', str(ep))
                summary = getattr(ep, 'summary', '')
                outcome = getattr(ep, 'outcome', '')
                parts.append(f"- Task: {task}")
                if summary:
                    parts.append(f"  Summary: {summary[:200]}")
                if outcome:
                    parts.append(f"  Outcome: {outcome}")

        if self.semantic:
            parts.append("\n## Relevant Knowledge")
            for fact in self.semantic[:5]:
                if hasattr(fact, 'to_text'):
                    parts.append(f"- {fact.to_text()}")
                else:
                    parts.append(f"- {str(fact)}")

        result = "\n".join(parts)
        # Rough truncation if needed
        if len(result) > max_tokens * 4:
            result = result[:max_tokens * 4] + "\n..."
        return result


class MemoryManager:
    """Unified interface to all memory layers.

    Usage:
        from src.memory.working_memory import WorkingMemory
        from src.memory.episodic import EpisodicMemoryStore, Episode
        from src.memory.semantic import SemanticMemoryStore

        manager = MemoryManager(
            working=WorkingMemory(system_prompt="You are an agent..."),
            episodic=EpisodicMemoryStore(),
            semantic=SemanticMemoryStore(),
        )

        # Recall across all layers
        recall = await manager.recall("How do I parse CSV files?")
        context = recall.to_context_string()

        # Learn from a completed task
        episode = Episode(task="Parse CSV", summary="...", outcome="success")
        await manager.learn(episode)
    """

    def __init__(self, working=None, episodic=None, semantic=None):
        self.working = working
        self.episodic = episodic
        self.semantic = semantic

    async def recall(self, query: str, limit: int = 5) -> MemoryRecall:
        """Search across all memory layers and return ranked results."""
        recall = MemoryRecall()

        if self.episodic:
            try:
                recall.episodic = await self.episodic.recall(query, limit=limit)
            except Exception as e:
                logger.warning(f"Episodic recall failed: {e}")

        if self.semantic:
            try:
                recall.semantic = await self.semantic.find_related(query, limit=limit)
            except Exception as e:
                logger.warning(f"Semantic recall failed: {e}")

        return recall

    async def learn(self, episode) -> str:
        """Store a completed task episode and extract knowledge.

        1. Store the full episode in episodic memory
        2. Extract entities and facts for semantic memory
        """
        episode_id = ""

        # Store in episodic memory
        if self.episodic:
            episode_id = await self.episodic.store(episode)

        # Extract basic facts for semantic memory
        if self.semantic and hasattr(episode, 'task') and hasattr(episode, 'outcome'):
            task = episode.task
            outcome = episode.outcome

            # Store task outcome as a fact
            await self.semantic.add_fact(
                subject=task[:100],
                predicate="resulted_in",
                object_val=outcome,
                source=f"episode:{episode_id}"
            )

            # Store tool usage facts
            if hasattr(episode, 'steps'):
                for step in episode.steps:
                    tool = step.get('tool') if isinstance(step, dict) else getattr(step, 'tool', None)
                    if tool:
                        await self.semantic.add_fact(
                            subject=task[:100],
                            predicate="used_tool",
                            object_val=tool,
                            source=f"episode:{episode_id}"
                        )

        logger.info(f"Learned from episode {episode_id}: {getattr(episode, 'task', '')[:50]}")
        return episode_id

    async def add_knowledge(self, subject: str, predicate: str, object_val: str,
                            confidence: float = 1.0, source: str = "") -> Optional[str]:
        """Add a knowledge fact to semantic memory."""
        if self.semantic:
            return await self.semantic.add_fact(subject, predicate, object_val,
                                                 confidence, source)
        return None

    async def recall_failures(self, limit: int = 5) -> List:
        """Get recent failure episodes for reflection."""
        if self.episodic:
            return await self.episodic.recall_failures(limit)
        return []

    async def get_stats(self) -> Dict[str, Any]:
        """Get statistics across all memory layers."""
        stats = {}
        if self.working:
            stats["working"] = self.working.get_stats()
        if self.episodic:
            stats["episodic"] = {"count": await self.episodic.count()}
        if self.semantic:
            stats["semantic"] = {
                "facts": await self.semantic.count_facts(),
                "entities": await self.semantic.count_entities(),
            }
        return stats
