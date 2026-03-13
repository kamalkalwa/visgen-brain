"""Graph state checkpointing for crash recovery and resume."""
import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field, asdict
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class NodeSnapshot:
    """Snapshot of a single node's state."""
    node_id: str
    task: str
    status: str  # "PENDING", "IN_PROGRESS", "COMPLETED", "FAILED"
    result: Optional[Any] = None
    error: Optional[str] = None
    in_degree: int = 0
    level: int = 0
    priority: str = "MEDIUM"
    created_at: Optional[str] = None
    completed_at: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "NodeSnapshot":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class GraphCheckpoint:
    """Complete snapshot of graph execution state."""
    checkpoint_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    graph_id: str = ""
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    node_snapshots: Dict[str, dict] = field(default_factory=dict)
    edges: Dict[str, List[str]] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    parent_checkpoint_id: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "checkpoint_id": self.checkpoint_id,
            "graph_id": self.graph_id,
            "timestamp": self.timestamp,
            "node_snapshots": self.node_snapshots,
            "edges": self.edges,
            "metadata": self.metadata,
            "parent_checkpoint_id": self.parent_checkpoint_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GraphCheckpoint":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), default=str)

    @classmethod
    def from_json(cls, json_str: str) -> "GraphCheckpoint":
        return cls.from_dict(json.loads(json_str))


class CheckpointStore(ABC):
    """Abstract interface for checkpoint storage backends."""

    @abstractmethod
    async def save(self, checkpoint: GraphCheckpoint) -> str:
        """Save a checkpoint. Returns checkpoint_id."""
        ...

    @abstractmethod
    async def load_latest(self, graph_id: str) -> Optional[GraphCheckpoint]:
        """Load the most recent checkpoint for a graph."""
        ...

    @abstractmethod
    async def load_by_id(self, checkpoint_id: str) -> Optional[GraphCheckpoint]:
        """Load a specific checkpoint by ID."""
        ...

    @abstractmethod
    async def list_checkpoints(self, graph_id: str, limit: int = 10) -> List[GraphCheckpoint]:
        """List checkpoints for a graph, most recent first."""
        ...

    @abstractmethod
    async def delete_old(self, graph_id: str, keep_last: int = 5) -> int:
        """Delete old checkpoints, keeping the N most recent. Returns count deleted."""
        ...


class InMemoryCheckpointStore(CheckpointStore):
    """In-memory checkpoint store for testing and development."""

    def __init__(self):
        self._store: Dict[str, GraphCheckpoint] = {}
        self._by_graph: Dict[str, List[str]] = {}

    async def save(self, checkpoint: GraphCheckpoint) -> str:
        self._store[checkpoint.checkpoint_id] = checkpoint
        if checkpoint.graph_id not in self._by_graph:
            self._by_graph[checkpoint.graph_id] = []
        self._by_graph[checkpoint.graph_id].append(checkpoint.checkpoint_id)
        logger.debug(f"Saved checkpoint {checkpoint.checkpoint_id} for graph {checkpoint.graph_id}")
        return checkpoint.checkpoint_id

    async def load_latest(self, graph_id: str) -> Optional[GraphCheckpoint]:
        ids = self._by_graph.get(graph_id, [])
        if not ids:
            return None
        return self._store.get(ids[-1])

    async def load_by_id(self, checkpoint_id: str) -> Optional[GraphCheckpoint]:
        return self._store.get(checkpoint_id)

    async def list_checkpoints(self, graph_id: str, limit: int = 10) -> List[GraphCheckpoint]:
        ids = self._by_graph.get(graph_id, [])
        return [self._store[cid] for cid in reversed(ids[-limit:])]

    async def delete_old(self, graph_id: str, keep_last: int = 5) -> int:
        ids = self._by_graph.get(graph_id, [])
        if len(ids) <= keep_last:
            return 0
        to_delete = ids[:-keep_last]
        for cid in to_delete:
            del self._store[cid]
        self._by_graph[graph_id] = ids[-keep_last:]
        return len(to_delete)


class MongoCheckpointStore(CheckpointStore):
    """MongoDB-backed checkpoint store for production use."""

    def __init__(self, mongo_uri: str, db_name: str = "visgen",
                 collection_name: str = "checkpoints"):
        try:
            from motor.motor_asyncio import AsyncIOMotorClient
        except ImportError:
            raise ImportError("motor is required for MongoCheckpointStore: pip install motor")
        self.client = AsyncIOMotorClient(mongo_uri)
        self.db = self.client[db_name]
        self.collection = self.db[collection_name]

    async def _ensure_indexes(self):
        """Create indexes for efficient queries."""
        await self.collection.create_index("graph_id")
        await self.collection.create_index("checkpoint_id", unique=True)
        await self.collection.create_index([("graph_id", 1), ("timestamp", -1)])

    async def save(self, checkpoint: GraphCheckpoint) -> str:
        doc = checkpoint.to_dict()
        await self.collection.replace_one(
            {"checkpoint_id": checkpoint.checkpoint_id},
            doc,
            upsert=True
        )
        logger.debug(f"Saved checkpoint {checkpoint.checkpoint_id} to MongoDB")
        return checkpoint.checkpoint_id

    async def load_latest(self, graph_id: str) -> Optional[GraphCheckpoint]:
        doc = await self.collection.find_one(
            {"graph_id": graph_id},
            sort=[("timestamp", -1)]
        )
        if doc:
            doc.pop("_id", None)
            return GraphCheckpoint.from_dict(doc)
        return None

    async def load_by_id(self, checkpoint_id: str) -> Optional[GraphCheckpoint]:
        doc = await self.collection.find_one({"checkpoint_id": checkpoint_id})
        if doc:
            doc.pop("_id", None)
            return GraphCheckpoint.from_dict(doc)
        return None

    async def list_checkpoints(self, graph_id: str, limit: int = 10) -> List[GraphCheckpoint]:
        cursor = self.collection.find(
            {"graph_id": graph_id}
        ).sort("timestamp", -1).limit(limit)
        results = []
        async for doc in cursor:
            doc.pop("_id", None)
            results.append(GraphCheckpoint.from_dict(doc))
        return results

    async def delete_old(self, graph_id: str, keep_last: int = 5) -> int:
        checkpoints = await self.list_checkpoints(graph_id, limit=1000)
        if len(checkpoints) <= keep_last:
            return 0
        to_delete = [cp.checkpoint_id for cp in checkpoints[keep_last:]]
        result = await self.collection.delete_many(
            {"checkpoint_id": {"$in": to_delete}}
        )
        logger.info(f"Deleted {result.deleted_count} old checkpoints for graph {graph_id}")
        return result.deleted_count


class FileCheckpointStore(CheckpointStore):
    """File-system checkpoint store. Simple, no dependencies."""

    def __init__(self, base_dir: str = ".checkpoints"):
        import os
        self.base_dir = base_dir
        os.makedirs(base_dir, exist_ok=True)

    def _graph_dir(self, graph_id: str) -> str:
        import os
        path = os.path.join(self.base_dir, graph_id)
        os.makedirs(path, exist_ok=True)
        return path

    async def save(self, checkpoint: GraphCheckpoint) -> str:
        import os
        path = os.path.join(self._graph_dir(checkpoint.graph_id),
                           f"{checkpoint.checkpoint_id}.json")
        with open(path, "w") as f:
            f.write(checkpoint.to_json())
        logger.debug(f"Saved checkpoint to {path}")
        return checkpoint.checkpoint_id

    async def load_latest(self, graph_id: str) -> Optional[GraphCheckpoint]:
        checkpoints = await self.list_checkpoints(graph_id, limit=1)
        return checkpoints[0] if checkpoints else None

    async def load_by_id(self, checkpoint_id: str) -> Optional[GraphCheckpoint]:
        import os
        import glob
        pattern = os.path.join(self.base_dir, "**", f"{checkpoint_id}.json")
        matches = glob.glob(pattern, recursive=True)
        if matches:
            with open(matches[0]) as f:
                return GraphCheckpoint.from_json(f.read())
        return None

    async def list_checkpoints(self, graph_id: str, limit: int = 10) -> List[GraphCheckpoint]:
        import os
        import glob
        pattern = os.path.join(self._graph_dir(graph_id), "*.json")
        files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
        results = []
        for fp in files[:limit]:
            with open(fp) as f:
                results.append(GraphCheckpoint.from_json(f.read()))
        return results

    async def delete_old(self, graph_id: str, keep_last: int = 5) -> int:
        import os
        import glob
        pattern = os.path.join(self._graph_dir(graph_id), "*.json")
        files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
        to_delete = files[keep_last:]
        for fp in to_delete:
            os.remove(fp)
        return len(to_delete)
