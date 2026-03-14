"""Tests for WorkingMemory, EpisodicMemoryStore, and SemanticMemoryStore."""

import pytest
from datetime import datetime, timedelta

from src.memory.working_memory import WorkingMemory, CoreMemoryBlock
from src.memory.episodic import EpisodicMemoryStore, Episode, EpisodeStep
from src.memory.semantic import SemanticMemoryStore, KnowledgeFact, Entity


class TestWorkingMemoryTurns:
    """Test turn add/get operations."""

    def test_add_turn(self, working_memory):
        working_memory.add_turn({"role": "user", "content": "Hello"})
        assert len(working_memory.recent_turns) == 1
        assert working_memory.recent_turns[0]["role"] == "user"
        assert working_memory.recent_turns[0]["content"] == "Hello"

    def test_add_multiple_turns(self, working_memory):
        working_memory.add_turn({"role": "user", "content": "Hello"})
        working_memory.add_turn({"role": "assistant", "content": "Hi there"})
        assert len(working_memory.recent_turns) == 2

    def test_all_turns_tracks_history(self, working_memory):
        for i in range(5):
            working_memory.add_turn({"role": "user", "content": f"Message {i}"})
        assert len(working_memory.all_turns) == 5

    def test_clear_removes_turns(self, working_memory):
        working_memory.add_turn({"role": "user", "content": "Hello"})
        working_memory.clear()
        assert len(working_memory.recent_turns) == 0
        assert len(working_memory.all_turns) == 0


class TestWorkingMemoryCompression:
    """Test context compression when limits exceeded."""

    def test_compression_triggers_on_threshold(self):
        wm = WorkingMemory(max_context_tokens=50, max_recent_turns=3,
                           compression_threshold=0.1)
        for i in range(10):
            wm.add_turn({"role": "user", "content": "A" * 200})

        assert len(wm.recent_turns) <= wm.max_recent_turns, (
            "Recent turns should be trimmed after compression"
        )

    def test_compression_creates_compressed_history(self):
        wm = WorkingMemory(max_context_tokens=50, max_recent_turns=3,
                           compression_threshold=0.1)
        for i in range(10):
            wm.add_turn({"role": "user", "content": f"Message {i} " + "A" * 100})

        assert wm.compressed_history != "", "Compressed history should be populated"


class TestCoreMemoryBlock:
    """Test CoreMemoryBlock operations."""

    def test_update_replaces_content(self):
        block = CoreMemoryBlock(label="test", content="Hello World")
        block.update("New Content")
        assert block.content == "New Content"

    def test_update_sets_timestamp(self):
        block = CoreMemoryBlock(label="test", content="Hello")
        assert block.updated_at is None
        block.update("World")
        assert block.updated_at is not None

    def test_update_truncates_when_exceeding_max_tokens(self):
        block = CoreMemoryBlock(label="test", content="short", max_tokens=5)
        # max_tokens=5 means ~20 chars max
        long_content = "A" * 100
        block.update(long_content)
        assert len(block.content) < 100

    def test_to_string_includes_label(self):
        block = CoreMemoryBlock(label="user_info", content="Name: Alice")
        text = block.to_string()
        assert "user_info" in text
        assert "Name: Alice" in text


class TestWorkingMemoryCoreBlocks:
    """Test core memory block management in WorkingMemory."""

    def test_add_and_get_core_block(self, working_memory):
        working_memory.add_core_block("user_info", "Name: Alice")
        retrieved = working_memory.get_core_block("user_info")
        assert retrieved is not None
        assert retrieved == "Name: Alice"

    def test_get_nonexistent_block_returns_none(self, working_memory):
        assert working_memory.get_core_block("missing") is None

    def test_update_existing_core_block(self, working_memory):
        working_memory.add_core_block("user_info", "Name: Alice")
        working_memory.add_core_block("user_info", "Name: Bob")
        assert working_memory.get_core_block("user_info") == "Name: Bob"


class TestWorkingMemoryBuildPrompt:
    """Test prompt building."""

    def test_build_prompt_returns_list(self, working_memory):
        working_memory.add_turn({"role": "user", "content": "Hello"})
        prompt = working_memory.build_prompt()
        assert isinstance(prompt, list)
        assert len(prompt) > 0

    def test_build_prompt_includes_system(self):
        wm = WorkingMemory(system_prompt="You are helpful")
        prompt = wm.build_prompt()
        assert prompt[0]["role"] == "system"
        assert "You are helpful" in prompt[0]["content"]

    def test_build_prompt_includes_recent_turns(self):
        wm = WorkingMemory(system_prompt="Test")
        wm.add_turn({"role": "user", "content": "Hello"})
        wm.add_turn({"role": "assistant", "content": "Hi"})
        prompt = wm.build_prompt()
        contents = [m["content"] for m in prompt]
        assert any("Hello" in c for c in contents)
        assert any("Hi" in c for c in contents)


class TestWorkingMemoryStats:
    """Test get_stats."""

    def test_get_stats(self, working_memory):
        working_memory.add_turn({"role": "user", "content": "Hello"})
        stats = working_memory.get_stats()
        assert "total_turns" in stats
        assert "recent_turns" in stats
        assert "core_blocks" in stats
        assert stats["total_turns"] == 1


class TestEpisodicMemoryStore:
    """Test episodic memory store and recall."""

    @pytest.mark.asyncio
    async def test_store_episode(self, episodic_store):
        episode = Episode(task="Search for weather data", outcome="success")
        episode_id = await episodic_store.store(episode)
        assert episode_id == episode.id
        count = await episodic_store.count()
        assert count == 1

    @pytest.mark.asyncio
    async def test_get_episode_by_id(self, episodic_store):
        episode = Episode(task="Findable episode", outcome="success")
        await episodic_store.store(episode)

        found = await episodic_store.get(episode.id)
        assert found is not None
        assert found.task == "Findable episode"

    @pytest.mark.asyncio
    async def test_get_returns_none_for_missing(self, episodic_store):
        found = await episodic_store.get("nonexistent")
        assert found is None

    @pytest.mark.asyncio
    async def test_recall_by_keyword(self, episodic_store):
        ep1 = Episode(task="Search for weather data", outcome="success")
        await episodic_store.store(ep1)

        ep2 = Episode(task="Calculate math problem", outcome="success")
        await episodic_store.store(ep2)

        results = await episodic_store.recall("weather", limit=5)
        assert len(results) > 0
        assert results[0].task == "Search for weather data"

    @pytest.mark.asyncio
    async def test_recall_respects_limit(self, episodic_store):
        for i in range(10):
            ep = Episode(task=f"Task {i} about testing", outcome="success")
            await episodic_store.store(ep)

        results = await episodic_store.recall("testing", limit=3)
        assert len(results) <= 3

    @pytest.mark.asyncio
    async def test_recall_by_outcome(self, episodic_store):
        ep1 = Episode(task="Successful task", outcome="success")
        await episodic_store.store(ep1)

        ep2 = Episode(task="Failed task", outcome="failure")
        await episodic_store.store(ep2)

        successes = await episodic_store.recall_by_outcome("success")
        assert len(successes) == 1
        assert successes[0].task == "Successful task"

    @pytest.mark.asyncio
    async def test_recall_failures(self, episodic_store):
        ep1 = Episode(task="Good task", outcome="success")
        await episodic_store.store(ep1)

        ep2 = Episode(task="Bad task", outcome="failure")
        await episodic_store.store(ep2)

        failures = await episodic_store.recall_failures(limit=5)
        assert len(failures) == 1
        assert failures[0].task == "Bad task"

    @pytest.mark.asyncio
    async def test_delete_episode(self, episodic_store):
        ep = Episode(task="To be deleted", outcome="success")
        await episodic_store.store(ep)
        assert await episodic_store.count() == 1

        deleted = await episodic_store.delete(ep.id)
        assert deleted is True
        assert await episodic_store.count() == 0

    @pytest.mark.asyncio
    async def test_delete_nonexistent_returns_false(self, episodic_store):
        deleted = await episodic_store.delete("nonexistent")
        assert deleted is False

    @pytest.mark.asyncio
    async def test_recall_with_min_importance(self, episodic_store):
        ep1 = Episode(task="Important task", outcome="success", importance=0.9)
        await episodic_store.store(ep1)

        ep2 = Episode(task="Minor task", outcome="success", importance=0.1)
        await episodic_store.store(ep2)

        results = await episodic_store.recall("task", min_importance=0.5)
        assert all(ep.importance >= 0.5 for ep in results)

    @pytest.mark.asyncio
    async def test_recall_with_outcome_filter(self, episodic_store):
        ep1 = Episode(task="Success task data", outcome="success")
        await episodic_store.store(ep1)

        ep2 = Episode(task="Failure task data", outcome="failure")
        await episodic_store.store(ep2)

        results = await episodic_store.recall("task data", outcome_filter="success")
        assert all(ep.outcome == "success" for ep in results)


class TestEpisodeDataclass:
    """Test Episode dataclass."""

    def test_episode_defaults(self):
        ep = Episode()
        assert ep.id is not None
        assert ep.task == ""
        assert ep.outcome == ""
        assert ep.importance == 0.5
        assert ep.created_at is not None

    def test_episode_to_dict(self):
        ep = Episode(task="Test task", outcome="success")
        d = ep.to_dict()
        assert d["task"] == "Test task"
        assert d["outcome"] == "success"

    def test_episode_from_dict(self):
        d = {"task": "Restored task", "outcome": "failure", "importance": 0.8}
        ep = Episode.from_dict(d)
        assert ep.task == "Restored task"
        assert ep.outcome == "failure"
        assert ep.importance == 0.8

    def test_episode_to_search_text(self):
        ep = Episode(task="Parse CSV", summary="Used pandas", outcome="success", tags=["data"])
        text = ep.to_search_text()
        assert "Parse CSV" in text
        assert "Used pandas" in text
        assert "success" in text


class TestEpisodeStep:
    """Test EpisodeStep dataclass."""

    def test_episode_step_defaults(self):
        step = EpisodeStep(action="search")
        assert step.action == "search"
        assert step.success is True
        assert step.tokens_used == 0

    def test_episode_step_with_tool(self):
        step = EpisodeStep(action="search", tool="web_search",
                           input_data="query", output_data="results")
        assert step.tool == "web_search"


class TestSemanticMemoryStore:
    """Test semantic memory store for facts and entities."""

    @pytest.mark.asyncio
    async def test_add_fact(self, semantic_store):
        fact_id = await semantic_store.add_fact("Python", "is_a", "programming language")
        assert isinstance(fact_id, str)

    @pytest.mark.asyncio
    async def test_query_facts_by_subject(self, semantic_store):
        await semantic_store.add_fact("Python", "is_a", "programming language")
        await semantic_store.add_fact("Python", "created_by", "Guido van Rossum")
        await semantic_store.add_fact("JavaScript", "is_a", "programming language")

        results = await semantic_store.query_subject("Python")
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_query_facts_by_object(self, semantic_store):
        await semantic_store.add_fact("Python", "is_a", "programming language")
        await semantic_store.add_fact("JavaScript", "is_a", "programming language")
        await semantic_store.add_fact("Python", "created_by", "Guido van Rossum")

        results = await semantic_store.query_object("programming language")
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_query_exact(self, semantic_store):
        await semantic_store.add_fact("Python", "is_a", "programming language")
        fact = await semantic_store.query_exact("Python", "is_a", "programming language")
        assert fact is not None
        assert fact.subject == "Python"

    @pytest.mark.asyncio
    async def test_query_exact_returns_none_for_missing(self, semantic_store):
        fact = await semantic_store.query_exact("Missing", "is_a", "nothing")
        assert fact is None

    @pytest.mark.asyncio
    async def test_find_related(self, semantic_store):
        await semantic_store.add_fact("Python", "is_a", "programming language")
        await semantic_store.add_fact("Cat", "is_a", "animal")

        results = await semantic_store.find_related("Python")
        assert len(results) >= 1
        assert any(f.subject == "Python" for f in results)

    @pytest.mark.asyncio
    async def test_add_entity(self, semantic_store):
        entity_id = await semantic_store.add_entity("Python", entity_type="language",
                                                     attributes={"version": "3.12"})
        assert isinstance(entity_id, str)

    @pytest.mark.asyncio
    async def test_get_entity_by_name(self, semantic_store):
        await semantic_store.add_entity("Python", entity_type="language")
        entity = await semantic_store.get_entity("Python")
        assert entity is not None
        assert entity.name == "Python"

    @pytest.mark.asyncio
    async def test_get_nonexistent_entity_returns_none(self, semantic_store):
        entity = await semantic_store.get_entity("Missing")
        assert entity is None

    @pytest.mark.asyncio
    async def test_entity_attributes(self, semantic_store):
        await semantic_store.add_entity("Python", attributes={"version": "3.12"})
        entity = await semantic_store.get_entity("Python")
        assert entity.attributes["version"] == "3.12"

    @pytest.mark.asyncio
    async def test_count_facts(self, semantic_store):
        await semantic_store.add_fact("A", "r", "B")
        await semantic_store.add_fact("C", "r", "D")
        count = await semantic_store.count_facts()
        assert count == 2

    @pytest.mark.asyncio
    async def test_count_entities(self, semantic_store):
        await semantic_store.add_entity("A")
        await semantic_store.add_entity("B")
        count = await semantic_store.count_entities()
        assert count == 2

    @pytest.mark.asyncio
    async def test_get_neighbors(self, semantic_store):
        await semantic_store.add_fact("Python", "is_a", "language")
        await semantic_store.add_fact("Django", "built_with", "Python")
        neighbors = await semantic_store.get_neighbors("Python")
        assert len(neighbors) >= 1

    @pytest.mark.asyncio
    async def test_delete_fact(self, semantic_store):
        fact_id = await semantic_store.add_fact("A", "r", "B")
        assert await semantic_store.count_facts() == 1
        deleted = await semantic_store.delete_fact(fact_id)
        assert deleted is True
        assert await semantic_store.count_facts() == 0


class TestKnowledgeFactDataclass:
    """Test KnowledgeFact dataclass."""

    def test_fact_fields(self):
        fact = KnowledgeFact(subject="Python", predicate="is_a", object="language")
        assert fact.subject == "Python"
        assert fact.predicate == "is_a"
        assert fact.object == "language"
        assert fact.confidence == 1.0

    def test_fact_to_text(self):
        fact = KnowledgeFact(subject="Python", predicate="is_a", object="language")
        text = fact.to_text()
        assert text == "Python is_a language"

    def test_fact_to_dict(self):
        fact = KnowledgeFact(subject="Python", predicate="is_a", object="language")
        d = fact.to_dict()
        assert d["subject"] == "Python"
        assert d["predicate"] == "is_a"
        assert d["object"] == "language"
