"""Semantic memory for knowledge facts and entities."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set
import uuid


@dataclass
class KnowledgeFact:
    """A single fact stored in semantic memory."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    subject: str = ""
    predicate: str = ""
    object: str = ""
    confidence: float = 1.0
    source: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def triple(self) -> str:
        return f"{self.subject} {self.predicate} {self.object}"


@dataclass
class Entity:
    """An entity with associated facts."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    entity_type: str = ""
    properties: Dict[str, Any] = field(default_factory=dict)
    fact_ids: Set[str] = field(default_factory=set)
    created_at: datetime = field(default_factory=datetime.utcnow)

    def add_property(self, key: str, value: Any):
        """Add or update a property."""
        self.properties[key] = value

    def get_property(self, key: str, default: Any = None) -> Any:
        """Get a property value."""
        return self.properties.get(key, default)


class SemanticMemoryStore:
    """
    Store for semantic knowledge (facts, entities, relationships).

    Supports:
    - Adding and querying facts (subject-predicate-object triples)
    - Entity management with properties
    - Simple text-based search
    """

    def __init__(self):
        self._facts: Dict[str, KnowledgeFact] = {}
        self._entities: Dict[str, Entity] = {}
        self._entity_name_index: Dict[str, str] = {}  # name -> entity_id

    def add_fact(self, subject: str, predicate: str, obj: str,
                 confidence: float = 1.0, source: str = "") -> KnowledgeFact:
        """Add a knowledge fact."""
        fact = KnowledgeFact(
            subject=subject,
            predicate=predicate,
            object=obj,
            confidence=confidence,
            source=source,
        )
        self._facts[fact.id] = fact

        # Auto-create/link entities
        for entity_name in [subject, obj]:
            if entity_name and entity_name in self._entity_name_index:
                entity_id = self._entity_name_index[entity_name]
                self._entities[entity_id].fact_ids.add(fact.id)

        return fact

    def query_facts(self, subject: Optional[str] = None, predicate: Optional[str] = None,
                    obj: Optional[str] = None) -> List[KnowledgeFact]:
        """Query facts by subject, predicate, and/or object."""
        results = []
        for fact in self._facts.values():
            if subject is not None and fact.subject != subject:
                continue
            if predicate is not None and fact.predicate != predicate:
                continue
            if obj is not None and fact.object != obj:
                continue
            results.append(fact)
        return results

    def search_facts(self, query: str) -> List[KnowledgeFact]:
        """Search facts by text matching."""
        query_lower = query.lower()
        results = []
        for fact in self._facts.values():
            if (query_lower in fact.subject.lower() or
                query_lower in fact.predicate.lower() or
                query_lower in fact.object.lower()):
                results.append(fact)
        return results

    def add_entity(self, name: str, entity_type: str = "",
                   properties: Optional[Dict[str, Any]] = None) -> Entity:
        """Add or update an entity."""
        if name in self._entity_name_index:
            entity = self._entities[self._entity_name_index[name]]
            if entity_type:
                entity.entity_type = entity_type
            if properties:
                entity.properties.update(properties)
            return entity

        entity = Entity(name=name, entity_type=entity_type, properties=properties or {})
        self._entities[entity.id] = entity
        self._entity_name_index[name] = entity.id
        return entity

    def get_entity(self, name: str) -> Optional[Entity]:
        """Get an entity by name."""
        entity_id = self._entity_name_index.get(name)
        if entity_id is None:
            return None
        return self._entities.get(entity_id)

    def get_entity_facts(self, entity_name: str) -> List[KnowledgeFact]:
        """Get all facts associated with an entity."""
        entity = self.get_entity(entity_name)
        if entity is None:
            return self.query_facts(subject=entity_name) + self.query_facts(obj=entity_name)
        return [self._facts[fid] for fid in entity.fact_ids if fid in self._facts]

    @property
    def fact_count(self) -> int:
        return len(self._facts)

    @property
    def entity_count(self) -> int:
        return len(self._entities)

    def clear(self):
        """Clear all facts and entities."""
        self._facts.clear()
        self._entities.clear()
        self._entity_name_index.clear()
