"""Tests for WorkingMemory, EpisodicMemoryStore, and SemanticMemoryStore."""

import time
import pytest
from datetime import datetime, timedelta

from src.memory.working_memory import WorkingMemory, CoreMemoryBlock, Message
from src.memory.episodic import EpisodicMemoryStore, Episode, EpisodeStep
from src.memory.semantic import SemanticMemoryStore, KnowledgeFact, Entity


class TestWorkingMemoryMessages:
    """Test message add/get operations."""

    def test_add_message(self, working_memory):
        msg = working_memory.add_message("user", "Hello")
        assert isinstance(msg, Message)
        assert msg.role == "user"
        assert msg.content == "Hello"

    def test_get_messages_returns_all(self, working_memory):
        working_memory.add_message("user", "Hello")
        working_memory.add_message("assistant", "Hi there")
        messages = working_memory.get_messages()
        assert len(messages) == 2

    def test_get_messages_with_limit(self, working_memory):
        for i in range(5):
            working_memory.add_message("user", f"Message {i}")
        messages = working_memory.get_messages(limit=3)
        assert len(messages) == 3
        assert messages[-1].content == "Message 4"

    def test_message_count(self, working_memory):
        working_memory.add_message("user", "one")
        working_memory.add_message("user", "two")
        assert working_memory.message_count == 2

    def test_get_context_string(self, working_memory):
        working_memory.add_message("user", "Hello")
        working_memory.add_message("assistant", "Hi")
        context = working_memory.get_context_string()
        assert "user: Hello" in context
        assert "assistant: Hi" in context

    def test_clear_removes_messages(self, working_memory):
        working_memory.add_message("user", "Hello")
        working_memory.clear()
        assert working_memory.message_count == 0


class TestWorkingMemoryCompression:
    """Test context compression when limits exceeded."""

    def test_compression_triggers_on_message_limit(self):
        wm = WorkingMemory(max_messages=5, max_tokens_estimate=99999)
        for i in range(8):
            wm.add_message("user", f"Message {i}")

        assert wm.message_count <= 5, (
            f"Message count ({wm.message_count}) should be compressed to at most max_messages"
        )

    def test_compression_triggers_on_token_limit(self):
        wm = WorkingMemory(max_messages=999, max_tokens_estimate=50)
        # Each message ~50 chars = ~12 tokens
        for i in range(10):
            wm.add_message("user", "A" * 50)

        assert wm.token_estimate <= 50, "Token estimate should be reduced after compression"

    def test_compression_preserves_system_messages(self):
        wm = WorkingMemory(max_messages=5, max_tokens_estimate=99999)
        wm.add_message("system", "You are a helpful assistant")
        for i in range(10):
            wm.add_message("user", f"Message {i}")

        messages = wm.get_messages()
        system_msgs = [m for m in messages if m.role == "system"]
        assert len(system_msgs) >= 1, "System messages should be preserved during compression"


class TestCoreMemoryBlock:
    """Test CoreMemoryBlock edit operations."""

    def test_edit_replaces_text(self):
        block = CoreMemoryBlock(name="test", content="Hello World")
        result = block.edit("World", "Python")
        assert result is True
        assert block.content == "Hello Python"

    def test_edit_returns_false_for_missing_text(self):
        block = CoreMemoryBlock(name="test", content="Hello World")
        result = block.edit("Missing", "Replacement")
        assert result is False
        assert block.content == "Hello World"

    def test_append_adds_text(self):
        block = CoreMemoryBlock(name="test", content="Hello", max_length=100)
        result = block.append(" World")
        assert result is True
        assert block.content == "Hello World"

    def test_append_fails_when_exceeding_max_length(self):
        block = CoreMemoryBlock(name="test", content="Hi", max_length=5)
        result = block.append("This is way too long")
        assert result is False
        assert block.content == "Hi"

    def test_replace_content(self):
        block = CoreMemoryBlock(name="test", content="Old", max_length=100)
        result = block.replace("New content")
        assert result is True
        assert block.content == "New content"

    def test_replace_fails_when_exceeding_max_length(self):
        block = CoreMemoryBlock(name="test", content="Short", max_length=5)
        result = block.replace("Too long content")
        assert result is False
        assert block.content == "Short"

    def test_edit_updates_timestamp(self):
        block = CoreMemoryBlock(name="test", content="Hello")
        original_time = block.updated_at
        time.sleep(0.01)
        block.edit("Hello", "World")
        assert block.updated_at > original_time


class TestWorkingMemoryCoreBlocks:
    """Test core memory block management in WorkingMemory."""

    def test_add_and_get_core_block(self, working_memory):
        block = working_memory.add_core_block("user_info", "Name: Alice")
        retrieved = working_memory.get_core_block("user_info")
        assert retrieved is not None
        assert retrieved.content == "Name: Alice"

    def test_get_nonexistent_block_returns_none(self, working_memory):
        assert working_memory.get_core_block("missing") is None


class TestEpisodicMemoryStore:
    """Test episodic memory store and recall."""

    def test_store_episode(self, episodic_store):
        episode = Episode(task_description="Search for weather data")
        episode.add_step("search", "Found weather API")
        episode.complete("Retrieved weather data", success=True)

        episodic_store.store(episode)
        assert episodic_store.count == 1

    def test_recall_by_keyword(self, episodic_store):
        ep1 = Episode(task_description="Search for weather data")
        ep1.complete("Found weather info")
        episodic_store.store(ep1)

        ep2 = Episode(task_description="Calculate math problem")
        ep2.complete("Computed result")
        episodic_store.store(ep2)

        results = episodic_store.recall("weather", limit=5)
        assert len(results) > 0
        assert results[0].task_description == "Search for weather data"

    def test_recall_respects_limit(self, episodic_store):
        for i in range(10):
            ep = Episode(task_description=f"Task {i} about testing")
            ep.complete(f"Done {i}")
            episodic_store.store(ep)

        results = episodic_store.recall("testing", limit=3)
        assert len(results) <= 3

    def test_recency_weighted_retrieval(self, episodic_store):
        old = Episode(
            task_description="Old search task",
            started_at=datetime.utcnow() - timedelta(hours=24)
        )
        old.complete("Found old data")
        episodic_store.store(old)

        new = Episode(task_description="New search task")
        new.complete("Found new data")
        episodic_store.store(new)

        # With high recency weight, newer should rank first
        results = episodic_store.recall("search", limit=2, recency_weight=0.9)
        assert len(results) == 2
        assert results[0].task_description == "New search task"

    def test_get_recent(self, episodic_store):
        for i in range(5):
            ep = Episode(task_description=f"Task {i}")
            episodic_store.store(ep)

        recent = episodic_store.get_recent(limit=3)
        assert len(recent) == 3
        assert recent[0].task_description == "Task 4"  # Most recent first

    def test_get_by_id(self, episodic_store):
        ep = Episode(task_description="Findable episode")
        episodic_store.store(ep)

        found = episodic_store.get_by_id(ep.id)
        assert found is not None
        assert found.task_description == "Findable episode"

    def test_get_by_id_returns_none_for_missing(self, episodic_store):
        assert episodic_store.get_by_id("nonexistent") is None

    def test_evicts_oldest_at_capacity(self):
        store = EpisodicMemoryStore(max_episodes=3)
        for i in range(5):
            ep = Episode(task_description=f"Task {i}")
            store.store(ep)

        assert store.count == 3
        # Oldest (Task 0, Task 1) should be evicted
        descriptions = [ep.task_description for ep in store.get_recent(10)]
        assert "Task 0" not in descriptions
        assert "Task 1" not in descriptions

    def test_episode_duration(self):
        ep = Episode()
        ep.complete("Done")
        assert ep.duration_seconds is not None
        assert ep.duration_seconds >= 0


class TestSemanticMemoryStore:
    """Test semantic memory store for facts and entities."""

    def test_add_fact(self, semantic_store):
        fact = semantic_store.add_fact("Python", "is_a", "programming language")
        assert isinstance(fact, KnowledgeFact)
        assert fact.subject == "Python"
        assert fact.predicate == "is_a"
        assert fact.object == "programming language"

    def test_query_facts_by_subject(self, semantic_store):
        semantic_store.add_fact("Python", "is_a", "programming language")
        semantic_store.add_fact("Python", "created_by", "Guido van Rossum")
        semantic_store.add_fact("JavaScript", "is_a", "programming language")

        results = semantic_store.query_facts(subject="Python")
        assert len(results) == 2

    def test_query_facts_by_predicate(self, semantic_store):
        semantic_store.add_fact("Python", "is_a", "programming language")
        semantic_store.add_fact("JavaScript", "is_a", "programming language")

        results = semantic_store.query_facts(predicate="is_a")
        assert len(results) == 2

    def test_query_facts_by_object(self, semantic_store):
        semantic_store.add_fact("Python", "is_a", "programming language")
        semantic_store.add_fact("JavaScript", "is_a", "programming language")
        semantic_store.add_fact("Python", "created_by", "Guido van Rossum")

        results = semantic_store.query_facts(obj="programming language")
        assert len(results) == 2

    def test_search_facts_by_text(self, semantic_store):
        semantic_store.add_fact("Python", "is_a", "programming language")
        semantic_store.add_fact("Cat", "is_a", "animal")

        results = semantic_store.search_facts("Python")
        assert len(results) == 1
        assert results[0].subject == "Python"

    def test_add_entity(self, semantic_store):
        entity = semantic_store.add_entity("Python", entity_type="language",
                                           properties={"version": "3.12"})
        assert isinstance(entity, Entity)
        assert entity.name == "Python"
        assert entity.entity_type == "language"

    def test_get_entity_by_name(self, semantic_store):
        semantic_store.add_entity("Python", entity_type="language")
        entity = semantic_store.get_entity("Python")
        assert entity is not None
        assert entity.name == "Python"

    def test_get_nonexistent_entity_returns_none(self, semantic_store):
        assert semantic_store.get_entity("Missing") is None

    def test_entity_properties(self, semantic_store):
        entity = semantic_store.add_entity("Python", properties={"version": "3.12"})
        assert entity.get_property("version") == "3.12"
        assert entity.get_property("missing", "default") == "default"

        entity.add_property("paradigm", "multi-paradigm")
        assert entity.get_property("paradigm") == "multi-paradigm"

    def test_fact_count(self, semantic_store):
        semantic_store.add_fact("A", "r", "B")
        semantic_store.add_fact("C", "r", "D")
        assert semantic_store.fact_count == 2

    def test_entity_count(self, semantic_store):
        semantic_store.add_entity("A")
        semantic_store.add_entity("B")
        assert semantic_store.entity_count == 2

    def test_clear_removes_everything(self, semantic_store):
        semantic_store.add_fact("A", "r", "B")
        semantic_store.add_entity("A")
        semantic_store.clear()
        assert semantic_store.fact_count == 0
        assert semantic_store.entity_count == 0

    def test_fact_triple_property(self):
        fact = KnowledgeFact(subject="Python", predicate="is_a", object="language")
        assert fact.triple == "Python is_a language"
