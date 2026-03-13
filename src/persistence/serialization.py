"""Helpers for serializing/deserializing NeuronGraph state."""
from typing import Any, Dict, Optional
import json
import logging

logger = logging.getLogger(__name__)


def safe_serialize(obj: Any) -> Any:
    """Serialize an object to JSON-safe types."""
    if obj is None:
        return None
    if isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, (list, tuple)):
        return [safe_serialize(item) for item in obj]
    if isinstance(obj, dict):
        return {str(k): safe_serialize(v) for k, v in obj.items()}
    if isinstance(obj, set):
        return list(obj)
    if hasattr(obj, 'to_dict'):
        return obj.to_dict()
    if hasattr(obj, '__dict__'):
        return {k: safe_serialize(v) for k, v in obj.__dict__.items()
                if not k.startswith('_')}
    try:
        json.dumps(obj)
        return obj
    except (TypeError, ValueError):
        return str(obj)


def serialize_graph_state(nodes: dict, edges: dict, metadata: Optional[dict] = None) -> dict:
    """Serialize a NeuronGraph's state for checkpointing.

    Args:
        nodes: Dict of node_id -> NeuronNode objects
        edges: Dict of node_id -> set of dependent node_ids
        metadata: Optional additional metadata
    """
    node_snapshots = {}
    for node_id, node in nodes.items():
        node_snapshots[node_id] = {
            "node_id": node_id,
            "task": getattr(node, 'task', ''),
            "status": getattr(node, 'state', getattr(node, 'status', 'UNKNOWN')),
            "result": safe_serialize(getattr(node, 'result', None)),
            "error": str(getattr(node, 'error', '')) if getattr(node, 'error', None) else None,
            "in_degree": getattr(node, 'node_in_degree', getattr(node, 'in_degree', 0)),
            "level": getattr(node, 'level', 0),
            "priority": str(getattr(node, 'priority', 'MEDIUM')),
        }

    serialized_edges = {
        node_id: list(deps) if isinstance(deps, set) else deps
        for node_id, deps in edges.items()
    }

    return {
        "node_snapshots": node_snapshots,
        "edges": serialized_edges,
        "metadata": safe_serialize(metadata) if metadata else {},
    }
