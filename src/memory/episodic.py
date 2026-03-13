"""Episodic memory — stores task execution experiences with hybrid retrieval.

Research basis:
- CoALA (Princeton): episodic memory as records of past experiences
- Synapse (arXiv:2601.02744): spreading activation for +7.2 F1 improvement
- Hybrid retrieval: similarity + recency + importance scoring
"""
import uuid
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)


@dataclass
class EpisodeStep:
    """A single step within a task episode."""
    action: str
    tool: Optional[str] = None
    input_data: Optional[str] = None
    output_data: Optional[str] = None
    success: bool = True
    duration_ms: Optional[int] = None
    tokens_used: int = 0


@dataclass
class Episode:
    """A complete task execution episode."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task: str = ""
    summary: str = ""
    outcome: str = ""  # "success", "failure", "partial"
    steps: List[Dict] = field(default_factory=list)
    importance: float = 0.5  # 0.0 to 1.0
    tags: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Episode":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def to_search_text(self) -> str:
        """Create text representation for embedding/search."""
        return f"Task: {self.task}\nSummary: {self.summary}\nOutcome: {self.outcome}\nTags: {', '.join(self.tags)}"


class EpisodicMemoryStore:
    """In-memory episodic memory store with hybrid retrieval.

    For production, replace with PostgreSQL + pgvector backend.

    Usage:
        store = EpisodicMemoryStore()

        # Store an episode
        episode = Episode(task="Parse CSV", summary="Used pandas to parse...", outcome="success")
        await store.store(episode)

        # Recall relevant episodes
        results = await store.recall("I need to parse a data file", limit=3)
    """

    def __init__(self):
        self._episodes: Dict[str, Episode] = {}
        self._embeddings: Dict[str, List[float]] = {}  # episode_id -> embedding

    async def store(self, episode: Episode) -> str:
        """Store a new episode."""
        self._episodes[episode.id] = episode
        logger.info(f"Stored episode {episode.id}: {episode.task[:50]}")
        return episode.id

    async def get(self, episode_id: str) -> Optional[Episode]:
        """Get episode by ID."""
        return self._episodes.get(episode_id)

    async def recall(self, query: str, limit: int = 5,
                     min_importance: float = 0.0,
                     outcome_filter: Optional[str] = None) -> List[Episode]:
        """Recall episodes using hybrid scoring.

        Scoring combines:
        - Text similarity (keyword overlap as proxy without embeddings)
        - Recency (newer episodes score higher)
        - Importance (user/system-assigned weight)
        """
        candidates = []
        query_words = set(query.lower().split())
        now = datetime.utcnow()

        for episode in self._episodes.values():
            if episode.importance < min_importance:
                continue
            if outcome_filter and episode.outcome != outcome_filter:
                continue

            # Text similarity (keyword overlap)
            episode_words = set(episode.to_search_text().lower().split())
            overlap = len(query_words & episode_words)
            similarity = overlap / max(len(query_words), 1)

            # Recency score (exponential decay over days)
            try:
                created = datetime.fromisoformat(episode.created_at)
                days_ago = (now - created).total_seconds() / 86400
                recency = 1.0 / (1.0 + days_ago)
            except (ValueError, TypeError):
                recency = 0.5

            # Combined score
            score = (0.5 * similarity) + (0.3 * recency) + (0.2 * episode.importance)
            candidates.append((score, episode))

        candidates.sort(key=lambda x: x[0], reverse=True)
        return [ep for _, ep in candidates[:limit]]

    async def recall_by_outcome(self, outcome: str, limit: int = 10) -> List[Episode]:
        """Get episodes filtered by outcome (success/failure)."""
        matching = [
            ep for ep in self._episodes.values()
            if ep.outcome == outcome
        ]
        matching.sort(key=lambda x: x.created_at, reverse=True)
        return matching[:limit]

    async def recall_failures(self, limit: int = 5) -> List[Episode]:
        """Get recent failure episodes for learning."""
        return await self.recall_by_outcome("failure", limit)

    async def count(self) -> int:
        return len(self._episodes)

    async def delete(self, episode_id: str) -> bool:
        if episode_id in self._episodes:
            del self._episodes[episode_id]
            self._embeddings.pop(episode_id, None)
            return True
        return False

    async def get_all(self, limit: int = 100) -> List[Episode]:
        episodes = sorted(
            self._episodes.values(),
            key=lambda x: x.created_at,
            reverse=True
        )
        return episodes[:limit]
