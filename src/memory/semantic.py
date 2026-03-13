"""Semantic memory — entity-relation knowledge store.

Research basis:
- CoALA: semantic memory as factual world knowledge
- GraphRAG: entity extraction + community detection
- Graphiti/Zep: temporal knowledge graph with bitemporal modeling

This is a simple implementation. For production, use Neo4j + Graphiti.
"""
import uuid
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)


@dataclass
class KnowledgeFact:
    """A single fact (subject-predicate-object triple)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    subject: str = ""
    predicate: str = ""
    object: str = ""
    confidence: float = 1.0
    source: str = ""  # Where this fact came from
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "KnowledgeFact":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def to_text(self) -> str:
        return f"{self.subject} {self.predicate} {self.object}"


@dataclass
class Entity:
    """An entity in the knowledge graph."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    entity_type: str = ""  # person, tool, concept, etc.
    attributes: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


class SemanticMemoryStore:
    """In-memory knowledge graph store.

    Stores entities and their relationships as triples.
    For production, replace with Neo4j + Graphiti for temporal knowledge graphs.

    Usage:
        store = SemanticMemoryStore()

        # Store facts
        await store.add_fact("Python", "is_a", "programming language")
        await store.add_fact("pandas", "is_used_for", "data analysis")
        await store.add_fact("pandas", "is_a", "Python library")

        # Query
        facts = await store.query_subject("pandas")
        # Returns: pandas is_used_for data analysis, pandas is_a Python library

        related = await store.find_related("data analysis")
        # Returns facts mentioning "data analysis"
    """

    def __init__(self):
        self._facts: Dict[str, KnowledgeFact] = {}
        self._entities: Dict[str, Entity] = {}
        # Indexes for fast lookup
        self._by_subject: Dict[str, Set[str]] = {}   # subject -> set of fact IDs
        self._by_object: Dict[str, Set[str]] = {}    # object -> set of fact IDs
        self._by_predicate: Dict[str, Set[str]] = {} # predicate -> set of fact IDs

    async def add_fact(self, subject: str, predicate: str, object_val: str,
                       confidence: float = 1.0, source: str = "") -> str:
        """Add a knowledge fact (triple)."""
        # Check for existing duplicate
        existing = await self.query_exact(subject, predicate, object_val)
        if existing:
            # Update confidence and source
            existing.confidence = max(existing.confidence, confidence)
            existing.updated_at = datetime.utcnow().isoformat()
            if source:
                existing.source = source
            return existing.id

        fact = KnowledgeFact(
            subject=subject,
            predicate=predicate,
            object=object_val,
            confidence=confidence,
            source=source,
        )
        self._facts[fact.id] = fact

        # Update indexes
        self._by_subject.setdefault(subject.lower(), set()).add(fact.id)
        self._by_object.setdefault(object_val.lower(), set()).add(fact.id)
        self._by_predicate.setdefault(predicate.lower(), set()).add(fact.id)

        logger.debug(f"Added fact: {subject} {predicate} {object_val}")
        return fact.id

    async def add_entity(self, name: str, entity_type: str = "",
                         attributes: Optional[Dict] = None) -> str:
        """Add or update an entity."""
        # Check for existing
        for eid, entity in self._entities.items():
            if entity.name.lower() == name.lower():
                if entity_type:
                    entity.entity_type = entity_type
                if attributes:
                    entity.attributes.update(attributes)
                return eid

        entity = Entity(name=name, entity_type=entity_type,
                       attributes=attributes or {})
        self._entities[entity.id] = entity
        return entity.id

    async def query_subject(self, subject: str) -> List[KnowledgeFact]:
        """Get all facts about a subject."""
        fact_ids = self._by_subject.get(subject.lower(), set())
        return [self._facts[fid] for fid in fact_ids if fid in self._facts]

    async def query_object(self, object_val: str) -> List[KnowledgeFact]:
        """Get all facts where something relates to this object."""
        fact_ids = self._by_object.get(object_val.lower(), set())
        return [self._facts[fid] for fid in fact_ids if fid in self._facts]

    async def query_exact(self, subject: str, predicate: str,
                          object_val: str) -> Optional[KnowledgeFact]:
        """Find an exact triple match."""
        subject_facts = self._by_subject.get(subject.lower(), set())
        for fid in subject_facts:
            fact = self._facts.get(fid)
            if (fact and
                fact.predicate.lower() == predicate.lower() and
                fact.object.lower() == object_val.lower()):
                return fact
        return None

    async def find_related(self, query: str, limit: int = 10) -> List[KnowledgeFact]:
        """Find facts related to a query string (keyword search)."""
        query_words = set(query.lower().split())
        scored = []

        for fact in self._facts.values():
            fact_words = set(fact.to_text().lower().split())
            overlap = len(query_words & fact_words)
            if overlap > 0:
                score = overlap * fact.confidence
                scored.append((score, fact))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [f for _, f in scored[:limit]]

    async def get_entity(self, name: str) -> Optional[Entity]:
        """Look up an entity by name."""
        for entity in self._entities.values():
            if entity.name.lower() == name.lower():
                return entity
        return None

    async def get_neighbors(self, entity_name: str) -> List[Tuple[str, str, str]]:
        """Get all entities connected to this one (1-hop neighborhood)."""
        results = []
        subject_facts = await self.query_subject(entity_name)
        for fact in subject_facts:
            results.append((fact.subject, fact.predicate, fact.object))

        object_facts = await self.query_object(entity_name)
        for fact in object_facts:
            results.append((fact.subject, fact.predicate, fact.object))

        return results

    async def count_facts(self) -> int:
        return len(self._facts)

    async def count_entities(self) -> int:
        return len(self._entities)

    async def delete_fact(self, fact_id: str) -> bool:
        fact = self._facts.pop(fact_id, None)
        if fact:
            self._by_subject.get(fact.subject.lower(), set()).discard(fact_id)
            self._by_object.get(fact.object.lower(), set()).discard(fact_id)
            self._by_predicate.get(fact.predicate.lower(), set()).discard(fact_id)
            return True
        return False

    async def get_all_facts(self, limit: int = 100) -> List[KnowledgeFact]:
        facts = sorted(self._facts.values(), key=lambda x: x.created_at, reverse=True)
        return facts[:limit]
