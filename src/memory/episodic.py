"""Episodic memory for storing and recalling task episodes."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid


@dataclass
class EpisodeStep:
    """A single step within an episode."""
    action: str
    result: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Episode:
    """A complete episode representing a task execution."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_description: str = ""
    steps: List[EpisodeStep] = field(default_factory=list)
    outcome: str = ""
    success: bool = False
    started_at: datetime = field(default_factory=datetime.utcnow)
    ended_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_step(self, action: str, result: str, **metadata) -> EpisodeStep:
        """Add a step to this episode."""
        step = EpisodeStep(action=action, result=result, metadata=metadata)
        self.steps.append(step)
        return step

    def complete(self, outcome: str, success: bool = True):
        """Mark episode as complete."""
        self.outcome = outcome
        self.success = success
        self.ended_at = datetime.utcnow()

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.ended_at is None:
            return None
        return (self.ended_at - self.started_at).total_seconds()


class EpisodicMemoryStore:
    """
    Store for episodic memories (task execution histories).

    Supports:
    - Storing complete episodes
    - Recency-weighted retrieval
    - Keyword-based search
    """

    def __init__(self, max_episodes: int = 100):
        self.max_episodes = max_episodes
        self._episodes: List[Episode] = []

    def store(self, episode: Episode):
        """Store an episode. Evicts oldest if at capacity."""
        self._episodes.append(episode)
        if len(self._episodes) > self.max_episodes:
            self._episodes.pop(0)

    def recall(self, query: str, limit: int = 5, recency_weight: float = 0.5) -> List[Episode]:
        """
        Recall episodes relevant to a query with recency weighting.

        Args:
            query: Search query string
            limit: Maximum episodes to return
            recency_weight: Weight given to recency (0=relevance only, 1=recency only)
        """
        if not self._episodes:
            return []

        scored = []
        query_lower = query.lower()
        now = datetime.utcnow()

        for i, ep in enumerate(self._episodes):
            # Simple keyword relevance score
            relevance = 0.0
            text = f"{ep.task_description} {ep.outcome}".lower()
            for word in query_lower.split():
                if word in text:
                    relevance += 1.0

            # Normalize relevance
            max_words = max(len(query_lower.split()), 1)
            relevance_score = relevance / max_words

            # Recency score (newer = higher)
            age_seconds = (now - ep.started_at).total_seconds()
            recency_score = 1.0 / (1.0 + age_seconds / 3600.0)

            # Combined score
            combined = (1.0 - recency_weight) * relevance_score + recency_weight * recency_score
            scored.append((combined, i, ep))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [ep for _, _, ep in scored[:limit]]

    def get_recent(self, limit: int = 10) -> List[Episode]:
        """Get most recent episodes."""
        return list(reversed(self._episodes[-limit:]))

    def get_by_id(self, episode_id: str) -> Optional[Episode]:
        """Get an episode by its ID."""
        for ep in self._episodes:
            if ep.id == episode_id:
                return ep
        return None

    @property
    def count(self) -> int:
        return len(self._episodes)

    def clear(self):
        """Clear all episodes."""
        self._episodes.clear()
