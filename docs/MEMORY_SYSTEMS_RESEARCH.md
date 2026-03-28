# Memory Systems, Knowledge Representation & Learning for Autonomous AI Agents
## Deep Research Report -- March 2026

---

## Table of Contents
1. [MemGPT / Letta Architecture](#1-memgpt--letta-architecture)
2. [Episodic Memory for Agents](#2-episodic-memory-for-agents)
3. [Knowledge Graphs for Agents](#3-knowledge-graphs-for-agents)
4. [Working Memory Management](#4-working-memory-management)
5. [Procedural Memory / Skill Learning](#5-procedural-memory--skill-learning)
6. [Experience Replay and Learning](#6-experience-replay-and-learning)
7. [Semantic Memory Organization](#7-semantic-memory-organization)
8. [Memory Consolidation](#8-memory-consolidation)
9. [Collaborative Memory](#9-collaborative-memory)
10. [Context Engineering (Manus)](#10-context-engineering-manus)

---

## 1. MemGPT / Letta Architecture

**Paper:** "MemGPT: Towards LLMs as Operating Systems" (Packer et al., UC Berkeley, 2023) -- https://arxiv.org/abs/2310.08560
**Production system:** Letta (formerly MemGPT) -- https://docs.letta.com/concepts/memgpt/

### Core Idea: LLM as Operating System

MemGPT draws a direct analogy between OS virtual memory and LLM context management. Just as an OS pages data between RAM and disk, MemGPT pages information between in-context memory (the prompt) and out-of-context storage (databases).

### Two-Tier Memory Architecture

```
Tier 1: Main Context (In-Context) -- analogous to RAM
  +-- System prompt (immutable)
  +-- Core Memory Blocks (read-write, always visible)
  |     +-- "persona" block: agent's identity, capabilities, instructions
  |     +-- "human" block: user preferences, facts, context
  |     +-- Custom blocks: any domain-specific structured data
  +-- Message Buffer (FIFO queue of recent messages)

Tier 2: External Context (Out-of-Context) -- analogous to disk
  +-- Recall Storage: complete message history, searchable by text/date
  +-- Archival Storage: long-term knowledge store with embedding-based retrieval
```

### Memory Tools (Self-Editing via Function Calling)

The agent manages its own memory through these tool calls:

**Core Memory Tools:**
- `core_memory_append(block_name, content)` -- add information to a memory block
- `core_memory_replace(block_name, old_str, new_str)` -- edit existing memory content
- `memory_rethink(block_name, new_content)` -- rewrite an entire memory block
- `memory_insert(block_name, content)` -- insert at specific position
- `memory_finish_edits()` -- signal completion of memory editing

**Archival Memory Tools:**
- `archival_memory_insert(content)` -- store information in long-term storage
- `archival_memory_search(query, page)` -- semantic search over archival storage (paginated)

**Recall Storage Tools:**
- `conversation_search(query, page)` -- search past conversations by content
- `conversation_search_date(start_date, end_date, page)` -- search by date range

### Context Overflow / Queue Eviction Policy

When prompt tokens exceed the configured `flush_token_count`:

1. The queue manager evicts the oldest N messages from the message buffer
2. A recursive summary is generated from the existing summary + evicted messages
3. The evicted messages are permanently stored in recall storage
4. The new summary replaces the old one in the context window
5. The agent can later retrieve evicted messages via `conversation_search()`

This creates a "living summary" that compresses conversation history while preserving searchable access to full details.

### Implementation Pattern for Your Agent

```python
# Conceptual architecture
class MemGPTAgent:
    def __init__(self):
        self.core_memory = {
            "persona": MemoryBlock(max_tokens=2000),
            "human": MemoryBlock(max_tokens=2000),
            # Add domain-specific blocks
        }
        self.message_buffer = deque(maxlen=None)  # managed by eviction
        self.recall_storage = VectorDB()  # e.g., ChromaDB, pgvector
        self.archival_storage = VectorDB()  # separate collection
        self.recursive_summary = ""
        self.flush_token_count = 4000  # trigger eviction threshold

    def build_context(self):
        return [
            system_prompt,
            f"<core_memory>\n{self.core_memory.serialize()}\n</core_memory>",
            f"<summary>{self.recursive_summary}</summary>",
            *self.message_buffer
        ]

    def on_context_overflow(self):
        evicted = self.message_buffer.popleft_n(EVICT_COUNT)
        self.recursive_summary = llm.summarize(
            self.recursive_summary, evicted
        )
        self.recall_storage.insert(evicted)
```

### Key Insight

The agent itself decides what to remember. The LLM acts as its own memory manager -- it can proactively write important facts to core memory, archive detailed information, and search for past context when needed. This self-directed memory management is what makes MemGPT fundamentally different from simple RAG.

**References:**
- Letta docs: https://docs.letta.com/concepts/memgpt/
- Memory Blocks deep-dive: https://www.letta.com/blog/memory-blocks
- Agent Memory guide: https://www.letta.com/blog/agent-memory
- Research background: https://docs.letta.com/concepts/letta/

---

## 2. Episodic Memory for Agents

### What Is Episodic Memory?

Episodic memory stores specific experiences -- "what happened, when, where, and in what context." For AI agents, this means recording task executions, conversations, tool interactions, successes, and failures as retrievable episodes.

### Storage Approaches Compared

| Approach | Strengths | Weaknesses | Best For |
|----------|-----------|------------|----------|
| **Vector DB** (ChromaDB, Pinecone, pgvector) | Semantic similarity search, simple | No temporal ordering, no relationships | Simple retrieval |
| **Relational DB** (PostgreSQL) | Structured queries, temporal ordering, joins | No native semantic search | Structured episodes with metadata |
| **Knowledge Graph** (Neo4j, Graphiti) | Relationships, traversal, temporal edges | Complex setup, harder to scale | Rich interconnected episodes |
| **Hybrid** (PostgreSQL + pgvector) | Best of both: structured + semantic | Single system complexity | Production systems |
| **Unified** (TigerData approach) | All in one PostgreSQL: vector + relational + temporal | Requires careful schema design | Reducing operational complexity |

### Episode Schema Design

```sql
-- Core episode table
CREATE TABLE episodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NOT NULL,
    episode_type VARCHAR(50),  -- 'task_execution', 'conversation', 'observation'
    content TEXT NOT NULL,
    content_embedding VECTOR(1536),
    summary TEXT,
    summary_embedding VECTOR(1536),

    -- Temporal
    started_at TIMESTAMP WITH TIME ZONE NOT NULL,
    ended_at TIMESTAMP WITH TIME ZONE,
    duration_seconds INTEGER,

    -- Context
    task_id UUID,
    parent_episode_id UUID,  -- for hierarchical episodes
    session_id UUID,

    -- Outcome
    success BOOLEAN,
    outcome_score FLOAT,  -- -1.0 to 1.0
    error_type VARCHAR(100),

    -- Importance scoring
    importance_score FLOAT DEFAULT 0.5,
    access_count INTEGER DEFAULT 0,
    last_accessed_at TIMESTAMP WITH TIME ZONE,

    -- Metadata
    metadata JSONB DEFAULT '{}',
    tags TEXT[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Episode steps for fine-grained replay
CREATE TABLE episode_steps (
    id UUID PRIMARY KEY,
    episode_id UUID REFERENCES episodes(id),
    step_number INTEGER NOT NULL,
    action_type VARCHAR(50),  -- 'tool_call', 'llm_inference', 'observation'
    action_input JSONB,
    action_output JSONB,
    reasoning TEXT,           -- chain-of-thought at this step
    tokens_used INTEGER,
    latency_ms INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for retrieval strategies
CREATE INDEX idx_episodes_embedding ON episodes
    USING ivfflat (content_embedding vector_cosine_ops);
CREATE INDEX idx_episodes_temporal ON episodes (started_at DESC);
CREATE INDEX idx_episodes_importance ON episodes (importance_score DESC);
CREATE INDEX idx_episodes_tags ON episodes USING GIN (tags);
```

### Retrieval Strategies

**1. Similarity-Based Retrieval:**
Find episodes semantically similar to the current situation. Use vector similarity search on episode embeddings. Best for: "Have I done something like this before?"

**2. Recency-Based Retrieval:**
Prioritize recent episodes. Simple temporal ordering. Best for: maintaining conversational continuity.

**3. Importance-Based Retrieval:**
Score episodes by importance (outcome magnitude, user feedback, access frequency). Best for: learning from critical experiences.

**4. Hybrid Scoring (Recommended):**
```python
def score_episode(episode, query_embedding, current_time):
    # Semantic relevance (0-1)
    similarity = cosine_similarity(query_embedding, episode.embedding)

    # Recency decay (exponential)
    hours_ago = (current_time - episode.created_at).total_seconds() / 3600
    recency = math.exp(-0.01 * hours_ago)  # half-life ~69 hours

    # Importance (0-1)
    importance = episode.importance_score

    # Weighted combination
    return 0.5 * similarity + 0.2 * recency + 0.3 * importance
```

### What Metadata to Capture

- **Task context:** goal, constraints, tools available, domain
- **Environmental state:** what files/data were present, system state
- **Decision points:** why the agent chose action A over action B
- **Outcome signals:** success/failure, user feedback, error messages
- **Resource usage:** tokens consumed, time taken, tools called
- **Emotional valence:** user satisfaction indicators

### Emerging Approaches (2025-2026)

**Google's Always-On Memory Agent** ditches vector databases entirely, using LLM-driven memory consolidation instead. Memories are continuously ingested, consolidated in the background, and retrieved without conventional vector search.

**Event-Centric Memory** (2026): "Memory Matters More: Event-Centric Memory as a Logic Map for Agent Searching and Reasoning" -- treats episodes as nodes in a logic map that guides future reasoning.

**MAGMA** (2026): "Multi-Graph based Agentic Memory Architecture" -- uses multiple graph structures to represent different aspects of episodic memory.

**References:**
- Survey: "Memory in the Age of AI Agents" -- https://arxiv.org/abs/2512.13564
- "AI Meets Brain: A Unified Survey on Memory Systems" -- https://arxiv.org/html/2512.23343v1
- Tiger Data unified approach: https://www.tigerdata.com/learn/building-ai-agents-with-persistent-memory-a-unified-database-approach

---

## 3. Knowledge Graphs for Agents

### GraphRAG (Microsoft)

**Paper:** "From Local to Global: A GraphRAG Approach to Query-Focused Summarization" -- https://arxiv.org/html/2404.16130v2
**Code:** https://github.com/microsoft/graphrag

#### How GraphRAG Works

```
Source Documents
    |
    v
[1. Text Chunking] -- Split into manageable chunks
    |
    v
[2. Entity & Relationship Extraction] -- LLM extracts entities + relations
    |
    v
[3. Entity Resolution] -- Merge duplicate entities
    |
    v
[4. Graph Construction] -- Build entity-relationship graph
    |
    v
[5. Community Detection] -- Leiden algorithm partitions into hierarchical communities
    |
    v
[6. Community Summarization] -- LLM summarizes each community
    |
    v
[7. Query Routing]
    +-- Local Search: entity-focused, subgraph traversal
    +-- Global Search: community summaries for thematic queries
```

#### Key Performance Numbers

- 72-83% comprehensiveness vs. baseline RAG's inability to answer global queries
- 62-82% diversity vs. baseline RAG's narrow responses
- **Cost concern:** $33K+ indexing cost for large datasets (as of 2024), but newer approaches have reduced this significantly
- Knowledge graph extraction costs 3-5x more than baseline RAG

#### Community Detection with Leiden Algorithm

The Leiden algorithm partitions the entity graph into hierarchical communities of closely related entities. Each community gets an LLM-generated summary describing the themes, key entities, and relationships within it. These summaries enable "global" queries that span the entire dataset -- something traditional RAG cannot do.

### Zep / Graphiti: Temporal Knowledge Graph for Agent Memory

**Paper:** "Zep: A Temporal Knowledge Graph Architecture for Agent Memory" -- https://arxiv.org/abs/2501.13956
**Code:** https://github.com/getzep/graphiti

#### Three-Tier Subgraph Architecture

```
Community Subgraph (highest level)
  |-- Community nodes: clusters of related entities
  |-- Community summaries: high-level thematic descriptions
  |
Semantic Entity Subgraph (mid level)
  |-- Entity nodes: people, places, concepts, events
  |-- Relationship edges: labeled, weighted, temporal
  |
Episode Subgraph (lowest level)
  |-- Episode nodes: raw messages, documents, JSON data
  |-- Non-lossy: preserves original input data
```

#### Bitemporal Modeling (Critical Innovation)

Every node and edge has TWO timestamps:
- **Event Time (T):** when the fact actually occurred in the real world
- **Ingestion Time (T'):** when the system learned about it

This enables queries like "What did we know about X as of date Y?" -- essential for agents that need to reason about information currency.

#### Hybrid Retrieval (No LLM Calls During Retrieval)

Zep combines multiple retrieval strategies without calling an LLM:
1. Semantic embedding search (vector similarity)
2. Keyword search (BM25)
3. Direct graph traversal
4. Reranking via: Reciprocal Rank Fusion (RRF), Maximal Marginal Relevance (MMR), graph-based episode-mentions reranker, node distance reranker
5. Optional cross-encoder reranking for highest quality

### Neo4j vs RDFlib vs Custom

| System | Best For | Scale | Agent Integration |
|--------|----------|-------|-------------------|
| **Neo4j** | Production KGs, Cypher queries, strong ecosystem | Millions of nodes | Best GraphRAG ecosystem, Graphiti built on it |
| **Amazon Neptune** | AWS-native, managed service | Large scale | Good for cloud-native agents |
| **RDFlib** | Standards-compliant, SPARQL, ontology-heavy | Small-medium | Academic/research |
| **Custom (in-memory)** | Speed, simplicity, embedded | Small | Fastest for single-agent |
| **NetworkX** | Prototyping, analysis | Small | Good for development |

### Ontology Design for Agent Knowledge

```
Agent Knowledge Ontology (recommended structure):

Entities:
  - Person (name, role, organization)
  - Concept (name, definition, domain)
  - Task (name, type, status, deadline)
  - Tool (name, capabilities, API_endpoint)
  - Document (title, content, source, date)
  - Event (description, timestamp, participants)

Relationships:
  - KNOWS (Person -> Concept, confidence: float)
  - USES (Person -> Tool, frequency: int)
  - DEPENDS_ON (Task -> Task)
  - CREATED_BY (Document -> Person)
  - RELATED_TO (Concept -> Concept, strength: float)
  - OCCURRED_AT (Event -> timestamp)
  - SUPERSEDES (Fact -> Fact, valid_from, valid_to)  # temporal

Meta-relationships:
  - DERIVED_FROM (any -> Episode, derivation_method)
  - CONFIDENCE (any edge, score: 0.0-1.0)
  - LAST_VERIFIED (any edge, timestamp)
```

### Auto-Populating KGs from Agent Interactions

```python
# Pipeline for automatic KG population
async def process_interaction(message, agent_state):
    # 1. Extract entities and relationships via LLM
    extraction = await llm.extract(
        prompt=ENTITY_EXTRACTION_PROMPT,
        content=message,
        existing_entities=kg.get_recent_entities(limit=50)
    )

    # 2. Resolve entities against existing graph
    resolved = entity_resolver.resolve(
        new_entities=extraction.entities,
        existing_entities=kg.search_similar(extraction.entities)
    )

    # 3. Detect conflicts with existing facts
    conflicts = conflict_detector.check(
        new_facts=extraction.relationships,
        existing_facts=kg.get_related_facts(resolved)
    )

    # 4. Apply updates (add, merge, invalidate, skip)
    for fact, conflict in zip(extraction.relationships, conflicts):
        if conflict.type == "CONTRADICTION":
            kg.invalidate(conflict.existing_fact, reason=message)
            kg.add(fact, source=message, confidence=extraction.confidence)
        elif conflict.type == "DUPLICATE":
            kg.merge(conflict.existing_fact, fact)
        else:
            kg.add(fact, source=message, confidence=extraction.confidence)

    # 5. Update community structure incrementally
    kg.update_communities(affected_nodes=resolved)
```

**References:**
- GraphRAG: https://microsoft.github.io/graphrag/
- Graphiti (Zep): https://github.com/getzep/graphiti
- Neo4j + Graphiti: https://neo4j.com/blog/developer/graphiti-knowledge-graph-memory/
- Production KG systems: https://medium.com/@claudiubranzan/from-llms-to-knowledge-graphs-building-production-ready-graph-systems-in-2025-2b4aff1ec99a

---

## 4. Working Memory Management

### The Context Window as Working Memory

The LLM's context window IS the agent's working memory. Everything the model can reason about must fit within it. This creates a fundamental tension: more context = better reasoning, but context windows have hard limits and attention degrades.

### The "Lost in the Middle" Problem

**Key finding:** LLMs recall information at the beginning and end of prompts with >80% accuracy, but accuracy drops below 40% for information buried in the middle. This creates a U-shaped attention curve.

**Solutions:**
1. **Place critical information at the beginning or end** of the context
2. **Use structured delimiters** (XML tags, headers) to help the model locate information
3. **Repeat key information** in both system prompt and near the end
4. **Chunk and retrieve** rather than stuffing everything in

### The Missing Memory Hierarchy (March 2026)

**Paper:** "The Missing Memory Hierarchy: Demand Paging for LLM Context Windows" -- https://arxiv.org/abs/2603.09023

This paper formalizes OS virtual memory concepts for LLM context:

```
L1: Active Generation Window
    - Tokens the model attends to on current API call
    - Small, fast, expensive per token
    - Eviction policy: least-recently-used with priority pinning

L2: Working Set
    - Content actively in use but not needed every turn
    - Fault-driven pinning: if evicted content is re-requested, promote to L2
    - Managed by demand paging

L3: Session History
    - Earlier conversation turns, completed tool interactions
    - Cooperative cleanup tags for compaction
    - Rolling summarization

L4: Cross-Session Persistent Memory
    - Archival storage, knowledge graphs
    - Explicit retrieval required

L5: Cold Storage
    - Rarely accessed historical data
    - Full episode logs, audit trails
```

**Production Results:** 93% context reduction (5,038KB to 339KB) over 681 turns in live deployment.

### Compaction Strategies Compared

**1. Sliding Window (simplest):**
Keep only the last N messages. Discard everything else.
- Pro: Simple, predictable token usage
- Con: Loses all historical context, no graceful degradation

**2. Recursive Summarization (MemGPT approach):**
Maintain a rolling summary that gets updated when messages are evicted.
- Pro: Preserves gist of entire conversation
- Con: Summary drift, loss of specific details, LLM call overhead

**3. Observation Masking (JetBrains, NeurIPS 2025):**
Keep action/reasoning history in full, but mask environment observations.
- Pro: Preserves decision-making chain, ~50% cost reduction
- Con: Loses raw observation data

**Key finding from JetBrains:** Simple observation masking performs as well as LLM summarization for agent context management, at lower cost. A hybrid of both achieves the best results (7-11% additional cost reduction).

**4. Hierarchical Summarization:**
```
Level 0: Raw messages (most recent N turns)
Level 1: Turn-level summaries (previous M turns)
Level 2: Session summaries (older sessions)
Level 3: Global agent summary (entire history)
```

**5. Token-Level Compression (LLMLingua):**
Prune individual tokens based on model perplexity signals.
- Pro: Fine-grained control, preserves critical tokens
- Con: Can break meaning if over-compressed

**6. Recoverable Compression (Manus approach):**
Drop content but preserve recovery handles:
- Web page content dropped if URL preserved
- File contents dropped if file path preserved
- Tool outputs dropped if tool call preserved (can re-execute)

### What to Keep vs Summarize vs Discard

```
ALWAYS KEEP (in full):
  - System prompt / persona
  - Core memory blocks
  - Current task/goal description
  - Most recent 2-3 turns (full detail)
  - Active tool calls and their results
  - Error messages and recovery actions

SUMMARIZE:
  - Older conversation turns (beyond last 3)
  - Completed sub-task results
  - Previous reasoning chains
  - Environmental observations

DISCARD (with recovery handle):
  - Raw web page HTML (keep URL)
  - Large file contents (keep path)
  - Verbose tool outputs (keep summary + re-execution capability)
  - Duplicate information
```

### Enterprise Impact

65% of enterprise AI failures in 2025 were attributed to context drift or memory loss during multi-step reasoning.

**References:**
- Demand Paging paper: https://arxiv.org/abs/2603.09023
- JetBrains "Complexity Trap": https://arxiv.org/abs/2508.21433
- JetBrains blog: https://blog.jetbrains.com/research/2025/12/efficient-context-management/
- Context compaction fundamentals: https://kargarisaac.medium.com/the-fundamentals-of-context-management-and-compaction-in-llms-171ea31741a2

---

## 5. Procedural Memory / Skill Learning

### VOYAGER: The Foundational Skill Library Approach

**Paper:** "Voyager: An Open-Ended Embodied Agent with Large Language Models" (Wang et al., 2023)
-- https://arxiv.org/abs/2305.16291
**Code:** https://github.com/MineDojo/Voyager

#### Three Core Components

**1. Automatic Curriculum:**
GPT-4 generates progressively harder tasks based on the agent's current state and exploration progress. The overarching goal: "discover as many diverse things as possible."

**2. Skill Library (Procedural Memory):**
```python
# Each skill is stored as:
{
    "skill_name": "mine_diamond_ore",
    "description": "Mine diamond ore using an iron pickaxe...",
    "description_embedding": [0.12, -0.34, ...],  # for retrieval
    "code": """
async function mineDiamondOre(bot) {
    // Check inventory for iron pickaxe
    const pickaxe = bot.inventory.findItem('iron_pickaxe');
    if (!pickaxe) {
        await craftIronPickaxe(bot);  // compositional: calls another skill
    }
    // Navigate to diamond level
    await bot.navigateTo(y=11);
    // Mine with strip mining pattern
    ...
}
""",
    "dependencies": ["craft_iron_pickaxe", "navigate_to"],
    "verified": True,
    "times_used": 14,
    "success_rate": 0.85
}
```

Skills are:
- **Temporally extended:** multi-step procedures, not single actions
- **Interpretable:** written in code with comments
- **Compositional:** skills call other skills, compounding capability
- **Indexed by embedding:** retrieved via semantic similarity for new tasks

**3. Iterative Prompting with Self-Verification:**
```
Loop:
  1. Generate code for the task
  2. Execute in environment
  3. Collect: environment feedback + execution errors + game state
  4. Self-verify: "Did I complete the task?" (LLM judgment)
  5. If not verified: feed errors back to LLM, refine code
  6. If verified: add to skill library with description
```

**Result:** VOYAGER discovered 3.3x more novel items than baselines (63 unique items in 160 iterations).

### MACLA: Hierarchical Procedural Memory (AAMAS 2026 -- Oral)

**Paper:** "Learning Hierarchical Procedural Memory for LLM Agents through Bayesian Selection and Contrastive Refinement"
-- https://arxiv.org/abs/2512.18950

MACLA keeps the LLM frozen and performs all adaptation in external procedural memory:

**1. Procedure Extraction:**
Compress 2,851 trajectories into 187 reusable procedures (15:1 compression)

**2. Bayesian Selection:**
Each procedure maintains a Beta distribution posterior over its success rate. Selection uses expected utility that balances:
- Relevance to current task
- Success probability
- Failure risk
- Information gain (exploration bonus)

**3. Contrastive Refinement:**
Compare successful and failed executions to:
- Tighten preconditions
- Repair action schemas
- Refine postconditions

**4. Hierarchical Composition:**
Discover conditional playbooks with control policies (skip, repeat, abort) for long-horizon tasks.

**Result:** 78.1% average performance across ALFWorld, WebShop, TravelPlanner, InterCodeSQL. Memory construction: 56 seconds (2,800x faster than fine-tuning).

### Memp: Exploring Agent Procedural Memory

**Paper:** https://arxiv.org/html/2508.06433v2

Memp builds lifelong procedural memory from agent trajectories:
- Stores both step-level instructions AND higher-level abstractions
- Confirms improved task efficiency and transfer across different LLM models
- Enables cross-model skill transfer

### Practical Implementation Pattern for Skill Learning

```python
class SkillLibrary:
    def __init__(self, vector_db, code_executor):
        self.vector_db = vector_db
        self.code_executor = code_executor
        self.skills = {}

    async def learn_skill(self, task_description, trajectory):
        """Extract a reusable skill from a successful task execution."""
        # 1. Analyze trajectory
        analysis = await llm.analyze(
            "Extract the reusable procedure from this trajectory. "
            "Write it as a function with clear preconditions and postconditions.",
            trajectory=trajectory
        )

        # 2. Generate skill code
        skill_code = await llm.generate_code(
            analysis.procedure,
            existing_skills=self.get_skill_signatures()
        )

        # 3. Verify skill (re-execute in sandbox)
        verified = await self.code_executor.test(skill_code, test_cases=3)

        if verified:
            skill = Skill(
                name=analysis.name,
                description=analysis.description,
                code=skill_code,
                preconditions=analysis.preconditions,
                postconditions=analysis.postconditions,
                embedding=embed(analysis.description),
                success_rate=BetaDistribution(alpha=1, beta=1)
            )
            self.skills[skill.name] = skill
            self.vector_db.upsert(skill)

    async def retrieve_skills(self, task_description, top_k=5):
        """Find relevant skills for a new task."""
        return self.vector_db.search(
            embed(task_description),
            top_k=top_k,
            filter={"verified": True}
        )

    def update_skill_stats(self, skill_name, success: bool):
        """Bayesian update of skill success rate."""
        skill = self.skills[skill_name]
        if success:
            skill.success_rate.alpha += 1
        else:
            skill.success_rate.beta += 1
```

**References:**
- VOYAGER: https://voyager.minedojo.org/
- MACLA: https://arxiv.org/abs/2512.18950
- Memp: https://arxiv.org/html/2508.06433v2
- Procedural Memory Benchmark: https://arxiv.org/pdf/2511.21730

---

## 6. Experience Replay and Learning

### AgentRR: Record & Replay for LLM Agents

**Paper:** "Get Experience from Practice: LLM Agents with Record & Replay" (2025)
-- https://arxiv.org/abs/2505.17716

#### Core Mechanism

```
RECORD Phase:
  1. Agent executes a task normally
  2. System records the complete interaction trace:
     - Every tool call and result
     - Every LLM reasoning step
     - Environmental observations
     - Decision points and alternatives considered
  3. Trace is summarized into a structured "experience"

REPLAY Phase:
  1. New similar task arrives
  2. System retrieves relevant experiences
  3. Experience serves as a plan/guide for the new task
  4. Agent follows the plan, adapting as needed
```

#### Multi-Level Experience Abstraction

**Low-Level Experiences:**
- Precise, concrete action sequences (specific UI operations, API calls)
- Enable rapid replay in highly similar environments
- High fidelity but low transferability

**High-Level Experiences:**
- Generalized procedural knowledge ("to do X, first check Y, then apply Z")
- Enable adaptation to new environments/task variations
- Lower fidelity but high transferability

#### Benefits
- Drastically reduces LLM calls (most steps replayed from pre-derived plan)
- Enables large-small model collaboration (large model records, small model replays)
- Supports privacy-aware execution (experiences can be sanitized)
- Envisions an experience repository for sharing across agents

### ReMe: Remember Me, Refine Me

**Paper:** "Remember Me, Refine Me: A Dynamic Procedural Memory Framework for Experience-Driven Agent Evolution" -- https://arxiv.org/abs/2512.10696
**Code:** https://github.com/agentscope-ai/ReMe

Three memory lifecycle mechanisms:

**1. Multi-Faceted Distillation:**
- Recognize success patterns from trajectories
- Analyze failure triggers
- Generate comparative insights (what worked vs what didn't)

**2. Context-Adaptive Reuse:**
- Scenario-aware indexing of historical insights
- Tailor past experiences to new contexts
- Not just "retrieve similar" but "adapt to current situation"

**3. Utility-Based Refinement:**
- Autonomously add validated memories
- Prune outdated or incorrect ones
- Maintain a compact, high-quality experience pool

### Reinforcement Learning from Task Outcomes

**Key approaches (2025-2026):**

**1. WSRL (Warm Start RL):**
Seed online fine-tuning with a small amount of "simulated offline data" to mitigate distribution mismatch between pre-training and task-specific fine-tuning. Warmup phase initializes replay buffer with online rollouts, then discards offline data.

**2. Meta's "Early Experience" Paradigm (October 2025):**
A middle-ground between supervised learning and pure RL for post-training. Combines structured demonstrations with reward-guided exploration.

**3. Experience Replay for LLMs:**
Store interaction data (state, action, reward, next_state) in replay buffers. Sample mini-batches to break temporal correlations. Apply to fine-tuning or in-context learning.

### Distillation of Successful Strategies

```python
class ExperienceReplay:
    def __init__(self):
        self.buffer = PrioritizedReplayBuffer(max_size=10000)

    async def record(self, task, trajectory, outcome):
        """Record a task execution."""
        experience = Experience(
            task=task,
            trajectory=trajectory,
            outcome=outcome,  # success/failure + score
            distilled_strategy=None
        )

        # Priority based on outcome magnitude and novelty
        priority = abs(outcome.score) * self.novelty_score(trajectory)
        self.buffer.add(experience, priority)

    async def distill_strategies(self, batch_size=32):
        """Periodically distill successful strategies."""
        successes = self.buffer.sample(
            batch_size,
            filter=lambda e: e.outcome.success
        )

        strategies = await llm.distill(
            "Analyze these successful task executions. "
            "Extract reusable strategies, patterns, and heuristics.",
            experiences=successes
        )

        return strategies  # Store in procedural memory

    async def learn_from_failures(self, batch_size=16):
        """Learn what NOT to do."""
        failures = self.buffer.sample(
            batch_size,
            filter=lambda e: not e.outcome.success
        )

        anti_patterns = await llm.analyze(
            "What went wrong in these executions? "
            "What should the agent avoid in future?",
            experiences=failures
        )

        return anti_patterns  # Store as negative examples
```

**References:**
- AgentRR: https://arxiv.org/abs/2505.17716
- ReMe: https://arxiv.org/abs/2512.10696
- Experience Replay survey: https://link.springer.com/article/10.1007/s10462-024-11062-0
- Continual Learning with Replay: https://arxiv.org/html/2505.12512v1

---

## 7. Semantic Memory Organization

### Architecture: Hybrid Structured + Unstructured Knowledge

The consensus in 2025-2026 is that production agents need BOTH:
- **Structured knowledge** (knowledge graphs) for precise recall, logical joins, relationship traversal
- **Unstructured knowledge** (vector embeddings) for semantic similarity, fuzzy matching, broad recall

### Mem0: Production Semantic Memory Layer

**Paper:** "Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory" -- https://arxiv.org/abs/2504.19413

#### Hybrid Datastore Architecture

```
               +-------------------+
               |    Mem0 Engine    |
               +-------------------+
              /         |          \
    +---------+   +-----------+   +--------+
    | Vector  |   | Key-Value |   | Graph  |
    |  Store  |   |   Store   |   | Store  |
    +---------+   +-----------+   +--------+
    Semantic      Quick access     Relationships
    similarity    to structured     between
    search        facts/prefs      entities
```

#### Memory Processing Pipeline

```
Phase 1: EXTRACTION
  Inputs: latest exchange + rolling summary + m recent messages
  -> LLM extracts candidate memories (facts, preferences, entities)

Phase 2: UPDATE (for each new fact)
  1. Find top-s similar entries in vector DB
  2. LLM decides one of four operations:
     - ADD: new information, no conflicts
     - UPDATE: existing entry needs modification
     - DELETE: information is now invalid/outdated
     - NOOP: already known, no change needed

Phase 3: GRAPH UPDATE (Mem0g variant)
  1. Entity Extractor identifies entities as nodes
  2. Relations Generator infers labeled edges
  3. Conflict Detector flags overlapping/contradictory elements
  4. Update Resolver decides: add, merge, invalidate, or skip
```

#### Performance (LOCOMO Benchmark)
- 26% higher accuracy vs. OpenAI's memory
- 91% lower p95 latency (1.44s vs 17.12s)
- 90% token reduction (1.8K vs 26K per conversation)

### MemOS: Memory Operating System

**Paper:** "MemOS: A Memory OS for AI System" -- https://arxiv.org/abs/2507.03724

Three memory substrates unified under one OS:

**1. Plaintext Memory:**
- Explicit knowledge: documents, knowledge graphs, prompt templates
- Editable, shareable, governance-compatible
- Organized hierarchically: task -> concept -> fact paths

**2. Activation Memory:**
- KV-caches, inference states, runtime semantics
- Captures "what the model was thinking"
- Enables session resumption

**3. Parameter Memory:**
- Knowledge embedded in model weights
- Optimized via lightweight training (LoRA)
- Represents deeply learned patterns

**MemCube:** Unified abstraction encapsulating all three memory types under standardized scheduling.

**Performance:** 159% improvement in temporal reasoning over OpenAI memory, 38.97% overall accuracy gain, 60.95% token overhead reduction.

### A-MEM: Zettelkasten-Inspired Self-Organizing Memory

**Paper:** "A-MEM: Agentic Memory for LLM Agents" (NeurIPS 2025)
-- https://arxiv.org/abs/2502.12110

Inspired by the Zettelkasten note-taking method:

```
Memory Note Structure:
{
    "id": "mem_abc123",
    "content": "User prefers Python over JavaScript for backend work",
    "context": "Discussed during project planning session",
    "keywords": ["python", "backend", "preference", "programming"],
    "tags": ["user_preference", "technical"],
    "links": [
        {"target": "mem_xyz789", "relationship": "related_to"},
        {"target": "mem_def456", "relationship": "contradicts"}
    ],
    "created_at": "2026-03-01T10:00:00Z",
    "importance": 0.8,
    "access_count": 5
}
```

Key principles:
- Each memory note contains contextual descriptions, keywords, and tags
- Bidirectional linking between related memories
- Self-organizing: the agent autonomously creates and maintains links
- Adapts across diverse tasks (not fixed memory structure)

### Concept Hierarchy Design

```
Domain Knowledge Organization:

Level 0: Domain
  e.g., "Software Engineering"

Level 1: Subdomain
  e.g., "Backend Development", "Frontend Development", "DevOps"

Level 2: Concept
  e.g., "API Design", "Database Optimization", "Caching Strategies"

Level 3: Specific Knowledge
  e.g., "Use connection pooling for PostgreSQL",
        "Redis TTL should match session duration"

Level 4: Instance/Example
  e.g., "Project X used pgBouncer with pool_size=20"

Relationship Types:
  IS_A (taxonomic): "Redis" IS_A "Cache"
  PART_OF (mereological): "Query Optimizer" PART_OF "PostgreSQL"
  DEPENDS_ON (functional): "API Gateway" DEPENDS_ON "Auth Service"
  CAUSES (causal): "Missing Index" CAUSES "Slow Query"
  SIMILAR_TO (analogical): "Redis Pub/Sub" SIMILAR_TO "Kafka Topics"
  SUPERSEDES (temporal): "React 19" SUPERSEDES "React 18"
```

### Inference Rules

```python
# Example inference rules for agent knowledge
INFERENCE_RULES = [
    # Transitivity
    Rule("IF A is_a B AND B is_a C THEN A is_a C"),

    # Dependency propagation
    Rule("IF A depends_on B AND B has_issue X THEN A may_have_issue X"),

    # Temporal supersession
    Rule("IF A supersedes B AND query.about(B) THEN suggest(A)"),

    # Expertise inference
    Rule("IF user frequently_uses TOOL AND TOOL is_a CATEGORY "
         "THEN user has_expertise_in CATEGORY"),
]
```

**References:**
- Mem0: https://arxiv.org/abs/2504.19413
- MemOS: https://arxiv.org/abs/2507.03724
- A-MEM: https://arxiv.org/abs/2502.12110
- Zep temporal KG: https://arxiv.org/abs/2501.13956
- ZBrain KG for agents: https://zbrain.ai/knowledge-graphs-for-agentic-ai/

---

## 8. Memory Consolidation

### The Biological Analogy

In biological systems, memory consolidation happens during sleep:
- Short-term memories are replayed and strengthened
- Irrelevant memories are pruned
- Related memories are linked and organized
- Redundant memories are merged
- Abstract patterns are extracted from specific experiences

### Consolidation Mechanisms for AI Agents

#### 1. Intelligent Decay

Memories are dynamically scored using a composite function:

```python
def memory_relevance_score(memory, current_time):
    """Composite score for memory retention decisions."""
    # Recency: exponential decay
    age_hours = (current_time - memory.last_accessed).total_seconds() / 3600
    recency = math.exp(-DECAY_RATE * age_hours)

    # Frequency: how often accessed (log-scaled)
    frequency = math.log1p(memory.access_count) / math.log1p(MAX_ACCESS)

    # Importance: outcome significance + user-specified utility
    importance = memory.importance_score

    # Relevance: connection density in knowledge graph
    connectivity = memory.link_count / MAX_LINKS

    # Weighted composite
    score = (
        0.25 * recency +
        0.20 * frequency +
        0.35 * importance +
        0.20 * connectivity
    )
    return score
```

Memories below a threshold are candidates for:
- Compression (merge with similar memories)
- Archival (move to cold storage)
- Deletion (truly irrelevant)

#### 2. Periodic Consolidation ("Sleep Cycles")

```python
async def consolidation_cycle(memory_store, kg):
    """Run periodically (e.g., daily or after N interactions)."""

    # Phase 1: Merge redundant memories
    clusters = memory_store.find_similar_clusters(threshold=0.92)
    for cluster in clusters:
        merged = await llm.merge_memories(cluster)
        memory_store.replace_cluster(cluster, merged)

    # Phase 2: Extract patterns from episodic memory
    recent_episodes = memory_store.get_episodes(last_n=100)
    patterns = await llm.extract_patterns(recent_episodes)
    for pattern in patterns:
        kg.add_or_update(pattern)  # Promote to semantic memory

    # Phase 3: Strengthen important connections
    high_value = memory_store.get_high_importance(top_k=50)
    for memory in high_value:
        # Re-embed with current context for better retrieval
        memory.embedding = embed(memory.content + memory.context)
        memory_store.update(memory)

    # Phase 4: Garbage collect
    stale = memory_store.get_below_threshold(
        score_threshold=0.1,
        min_age_hours=168  # 1 week old minimum
    )
    for memory in stale:
        if memory.link_count == 0:  # no connections
            memory_store.delete(memory)
        else:
            memory_store.archive(memory)  # compress but keep

    # Phase 5: Update summaries
    memory_store.regenerate_summaries()
```

#### 3. Tiered Storage Movement

```
Hot tier (in-context/core memory):
  - Active task context
  - Recent interactions
  - Frequently accessed facts

Warm tier (vector DB / fast retrieval):
  - Session history
  - Learned skills
  - Domain knowledge

Cold tier (compressed / archival):
  - Old episode logs
  - Superseded facts
  - Rarely accessed memories

Frozen tier (deletion candidates):
  - No accesses in >30 days
  - Low importance score
  - No graph connections
  - Reviewed before final deletion
```

#### 4. Conflict Resolution During Consolidation

When consolidation finds contradictory memories:
1. Check temporal ordering (newer facts typically supersede older ones)
2. Check source reliability (first-party observation > hearsay)
3. Check corroboration (facts supported by multiple memories win)
4. If unresolvable, flag for user review and keep both with confidence scores

### Key Challenges

- **Memory inflation:** Agents accumulate memories faster than they can prune them
- **Contextual degradation:** Over time, memories lose context about WHY they were stored
- **Error accumulation:** Small inaccuracies compound during summarization/merging

**References:**
- "Memory in the Age of AI Agents" survey: https://arxiv.org/abs/2512.13564
- Memory consistency insights: https://sparkco.ai/blog/mastering-memory-consistency-in-ai-agents-2025-insights
- AWS AgentCore memory: https://aws.amazon.com/blogs/machine-learning/building-smarter-ai-agents-agentcore-long-term-memory-deep-dive/
- ReMe framework: https://github.com/agentscope-ai/ReMe

---

## 9. Collaborative Memory

### The Problem

When multiple agents collaborate, they face:
- **Information asymmetry:** different agents know different things
- **Memory silos:** each agent's memory is isolated
- **Consistency:** agents must operate on coherent, up-to-date facts
- **Privacy:** some knowledge shouldn't be shared across all agents
- **Scale:** communication overhead approaches O(N^2) with agent count

### Collaborative Memory Architecture (2025)

**Paper:** "Collaborative Memory: Multi-User Memory Sharing in LLM Agents with Dynamic Access Control" -- https://arxiv.org/abs/2505.18279

#### Dual-Tier Memory Architecture

```
Agent A                    Agent B                    Agent C
+--------+                +--------+                +--------+
|Private |                |Private |                |Private |
|Memory  |                |Memory  |                |Memory  |
+--------+                +--------+                +--------+
    |                         |                         |
    +-----+-------------------+-------------------+-----+
          |                                       |
    +-----v---------------------------------------v-----+
    |              SHARED MEMORY POOL                    |
    |  (Vector DB / Knowledge Graph / Document Store)    |
    |                                                    |
    |  Access Control: Dynamic Bipartite Access Graph    |
    |  - Read policies per agent per memory segment      |
    |  - Write policies with conflict resolution         |
    +----------------------------------------------------+
```

#### Dynamic Bipartite Access Graph

Maps agents to memory segments with fine-grained permissions:
- Agent A can read/write to segments {S1, S2, S3}
- Agent B can read {S1, S2}, write {S2}
- Agent C can read {S1}, write {S3}

Permissions can change dynamically based on task context.

### Memory as a Service (MaaS)

**Paper:** "Memory as a Service: Rethinking Contextual Memory as Service-Oriented Modules for Collaborative Agents" -- https://arxiv.org/abs/2506.22815

MaaS decouples memory from individual agents and treats it as an independent, callable service:

```
Traditional: Agent owns Memory (bound, siloed)
MaaS:        Memory is a Service (independent, composable, governed)

Benefits:
- Cross-agent knowledge transfer without direct communication
- Privacy-aware: memory has its own access policies
- Scalable: avoids O(N^2) agent-to-agent communication
- Composable: agents can "subscribe" to relevant memory services
```

### G-Memory: Three-Tier Graph for Multi-Agent Memory

```
Tier 1: Interaction Graphs
  - Raw utterances and actions from each agent
  - Preserves provenance (who said/did what)

Tier 2: Query Graphs
  - Task instances and their relationships
  - "What was the result of task X?"

Tier 3: Insight Graphs
  - Generalized knowledge extracted from patterns
  - "When doing X, approach Y works better than Z"

Bi-directional traversal:
  Insight -> Query -> Interaction (specificity)
  Interaction -> Query -> Insight (abstraction)
```

### Shared Memory Topologies

| Topology | Description | Pros | Cons |
|----------|-------------|------|------|
| **Centralized** | Single shared memory pool | Simple consistency | Single point of failure, bottleneck |
| **Distributed** | Each agent owns local memory, syncs selectively | Fault tolerant, privacy | Consistency is hard |
| **Hierarchical** | Team leads aggregate sub-team memories | Scalable, organized | Latency in propagation |
| **Federated** | Local memories with shared index/metadata | Best privacy | Complex retrieval |

### Conflict Resolution Strategies

```python
async def resolve_memory_conflict(fact_a, fact_b, context):
    """Resolve conflicting facts from different agents."""

    # 1. Temporal: newer observation wins (if both reliable)
    if fact_a.observed_at > fact_b.observed_at:
        return fact_a, "newer_observation"

    # 2. Source authority: some agents are more authoritative for certain domains
    auth_a = get_authority_score(fact_a.source_agent, fact_a.domain)
    auth_b = get_authority_score(fact_b.source_agent, fact_b.domain)
    if abs(auth_a - auth_b) > AUTHORITY_THRESHOLD:
        return (fact_a if auth_a > auth_b else fact_b), "authority"

    # 3. Corroboration: check if other agents support either version
    supporters_a = count_corroborating_agents(fact_a)
    supporters_b = count_corroborating_agents(fact_b)
    if supporters_a != supporters_b:
        return (fact_a if supporters_a > supporters_b else fact_b), "corroboration"

    # 4. If still unresolved: keep both with provenance
    return ConflictedFact(versions=[fact_a, fact_b]), "unresolved"
```

### Collaborative Pruning

Multiple agents can vote on memory relevance:
- If >50% of agents with access haven't accessed a shared memory in N days, candidate for archival
- If the originating agent marks a fact as outdated, propagate invalidation

**References:**
- Collaborative Memory: https://arxiv.org/abs/2505.18279
- MaaS: https://arxiv.org/abs/2506.22815
- Multi-Agent Memory (Computer Architecture perspective): https://arxiv.org/html/2603.10062
- Memory in Multi-Agent Systems survey: https://www.techrxiv.org/users/1007269/articles/1367390

---

## 10. Context Engineering (Manus)

### Source

"Context Engineering for AI Agents: Lessons from Building Manus"
-- https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus

### Core Philosophy

Context engineering is NOT prompt engineering. Prompt engineering is about crafting the right words. Context engineering is about designing a system that provides the right information and tools, in the right format, at the right time.

### Key Metric: KV-Cache Hit Rate

This is the single most important metric for production agents, according to Manus. The input-to-output token ratio is ~100:1 (context grows with every step; output is relatively short). Optimizing cache hits directly reduces cost and latency.

### The Four Principles of Context Engineering

**1. Stable Prefixes**
- Even a single token difference invalidates the entire KV-cache downstream
- System prompts and tool definitions must be IDENTICAL across turns
- JSON key ordering must be deterministic
- Never insert dynamic content (timestamps, random IDs) into the prefix

**2. Append-Only Context**
- Never modify previous actions or observations
- Each turn appends to the context; nothing is edited in place
- This ensures maximum KV-cache reuse across turns

**3. Explicit Cache Breakpoints**
- Mark logical boundaries in the context where cache invalidation is acceptable
- Place dynamic content AFTER stable content
- Structure: [stable system prompt] [stable tools] [BREAKPOINT] [dynamic memory] [conversation]

**4. Recoverable Compression**
- When you must reduce context, preserve recovery handles:
  - Drop web content but keep URLs (can re-fetch)
  - Drop file content but keep paths (can re-read)
  - Drop tool output but keep tool calls (can re-execute)
- Achieves 100:1 compression while maintaining full recoverability

### Tool Management via Logits Masking

Instead of dynamically adding/removing tools (which changes the prompt prefix and destroys KV-cache), Manus:
1. Keeps ALL tool definitions in the prompt at ALL times (stable prefix)
2. Uses logits masking to prevent the model from selecting certain tools
3. This preserves cache coherence while controlling the action space

Implementation:
```python
# Conceptual approach
def mask_tools(logits, allowed_tools, tool_token_map):
    """Mask logits for disallowed tool tokens."""
    for tool_name, token_ids in tool_token_map.items():
        if tool_name not in allowed_tools:
            for token_id in token_ids:
                logits[token_id] = float('-inf')
    return logits
```

### Context Window Structure in Manus

```
[STABLE PREFIX -- never changes, maximum KV-cache reuse]
  +-- System prompt (agent persona, capabilities, rules)
  +-- Tool definitions (ALL tools, always present)
  +-- Static instructions

[CACHE BREAKPOINT]

[SEMI-STABLE -- changes infrequently]
  +-- Core memory blocks (user preferences, task context)
  +-- Retrieved knowledge (from RAG/KG)

[DYNAMIC -- grows with each turn]
  +-- Conversation history (append-only)
  |   +-- Older turns: summarized or observation-masked
  |   +-- Recent turns: full detail (preserves "rhythm")
  +-- Current tool call and result

[MOST RECENT -- always full detail]
  +-- Last 2-3 turns in raw format
  +-- This preserves formatting style and prevents quality degradation
```

### File System as Unlimited External Memory

Manus treats the file system as the agent's external brain:
- Write intermediate results to files instead of keeping them in context
- Read files back when needed
- Achieves practically unlimited memory capacity
- The context only needs to hold file paths, not file contents

### Context Reduction: What to Summarize

When summarizing older turns, Manus:
- Keeps the most recent tool calls in full raw format
- This preserves the model's "rhythm" -- its formatting style and output patterns
- Summarizing recent turns causes quality degradation
- Only summarize turns that are far enough in the past

### Manus Wide Research: Beyond the Context Window

**Blog post:** https://manus.im/blog/manus-wide-research-solve-context-problem

For research tasks that exceed a single context window, Manus uses:
- Multiple parallel research agents, each with their own context
- Results are aggregated and synthesized
- This avoids the quality degradation of stuffing everything into one context

### Implementation Checklist for Your Agent

```
[ ] Measure KV-cache hit rate as a primary metric
[ ] Make system prompts and tool definitions deterministic and stable
[ ] Use append-only context -- never edit previous turns
[ ] Place dynamic content after stable content
[ ] Keep ALL tools defined always; use logits masking to control availability
[ ] Implement recoverable compression (keep handles, drop content)
[ ] Use the file system for overflow (write to files, keep paths in context)
[ ] Keep last 2-3 turns in full detail to preserve output quality
[ ] Summarize only older turns, never recent ones
[ ] For large research tasks, use multiple parallel contexts
```

**References:**
- Manus context engineering: https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus
- Manus wide research: https://manus.im/blog/manus-wide-research-solve-context-problem
- Philipp Schmid Part 2: https://www.philschmid.de/context-engineering-part-2
- Galileo deep dive: https://galileo.ai/blog/context-engineering-for-agents
- ZenML summary: https://www.zenml.io/llmops-database/context-engineering-strategies-for-production-ai-agents

---

## Synthesis: Recommended Architecture for the Best Autonomous Agent

Based on all the research above, here is a unified memory architecture:

```
+================================================================+
|                    AGENT MEMORY ARCHITECTURE                    |
+================================================================+

LAYER 1: WORKING MEMORY (Context Window)
  Managed via: Context Engineering (Manus principles)
  +-- Stable prefix (system prompt + tools)     [KV-cache optimized]
  +-- Core memory blocks (MemGPT-style)         [self-editing]
  +-- Recent conversation (append-only)          [full detail]
  +-- Older conversation (observation-masked)    [compressed]
  +-- Current task state                         [always present]

LAYER 2: SHORT-TERM MEMORY (Session-Level)
  Managed via: Recall storage + recursive summarization
  +-- Full message history                       [searchable]
  +-- Session summaries                          [auto-generated]
  +-- Working file system                        [unlimited overflow]

LAYER 3: EPISODIC MEMORY (Experience Store)
  Managed via: PostgreSQL + pgvector (hybrid)
  +-- Task execution traces                      [with outcomes]
  +-- Distilled strategies                       [from experience replay]
  +-- Failure analysis                           [anti-patterns]
  Retrieval: Hybrid scoring (similarity + recency + importance)

LAYER 4: SEMANTIC MEMORY (Knowledge Store)
  Managed via: Mem0-style hybrid (vector + graph + KV)
  +-- Knowledge graph (Neo4j/Graphiti)           [entities + relations]
  +-- Concept hierarchies                        [domain knowledge]
  +-- User preferences and facts                 [personalization]
  Retrieval: Graph traversal + vector search + BM25

LAYER 5: PROCEDURAL MEMORY (Skill Library)
  Managed via: VOYAGER/MACLA-style skill store
  +-- Verified code skills                       [with embeddings]
  +-- Bayesian success tracking                  [per skill]
  +-- Hierarchical composition                   [skills call skills]
  Retrieval: Semantic similarity on skill descriptions

CROSS-CUTTING CONCERNS:
  +-- Memory Consolidation                       [periodic "sleep cycles"]
  +-- Intelligent Decay                          [score-based pruning]
  +-- Conflict Resolution                        [temporal + authority]
  +-- Experience Replay                          [record + distill]
  +-- Collaborative Memory (if multi-agent)      [MaaS pattern]

+================================================================+

Technology Stack:
  - PostgreSQL + pgvector: episodic memory, recall storage
  - Neo4j + Graphiti: knowledge graph with temporal edges
  - Redis: KV cache for hot memory, activation state
  - File system: unlimited overflow, intermediate results
  - LLM: memory manager (self-editing), consolidation, distillation
```

### Priority Order for Implementation

1. **Context engineering** (Manus principles) -- biggest immediate impact
2. **Core memory blocks** (MemGPT-style self-editing) -- enables personalization
3. **Episodic memory with hybrid retrieval** -- learn from past tasks
4. **Procedural memory / skill library** -- compound capability over time
5. **Knowledge graph** (Graphiti/Zep) -- structured domain knowledge
6. **Memory consolidation** -- maintain quality at scale
7. **Experience replay** -- systematic learning from outcomes
8. **Collaborative memory** -- only if multi-agent

---

## Key Papers Reference List

| Paper | Year | Topic | Link |
|-------|------|-------|------|
| MemGPT: Towards LLMs as Operating Systems | 2023 | Memory hierarchy | https://arxiv.org/abs/2310.08560 |
| From Local to Global: GraphRAG | 2024 | Knowledge graphs | https://arxiv.org/abs/2404.16130 |
| Zep: Temporal Knowledge Graph | 2025 | Temporal KG | https://arxiv.org/abs/2501.13956 |
| A-MEM: Agentic Memory | 2025 | Self-organizing memory | https://arxiv.org/abs/2502.12110 |
| Mem0: Scalable Long-Term Memory | 2025 | Production memory layer | https://arxiv.org/abs/2504.19413 |
| AgentRR: Record & Replay | 2025 | Experience learning | https://arxiv.org/abs/2505.17716 |
| Collaborative Memory | 2025 | Multi-agent memory | https://arxiv.org/abs/2505.18279 |
| MaaS: Memory as a Service | 2025 | Service-oriented memory | https://arxiv.org/abs/2506.22815 |
| MemOS: Memory Operating System | 2025 | Unified memory OS | https://arxiv.org/abs/2507.03724 |
| The Complexity Trap | 2025 | Context management | https://arxiv.org/abs/2508.21433 |
| Memp: Agent Procedural Memory | 2025 | Skill learning | https://arxiv.org/abs/2508.06433 |
| Procedural Memory Benchmark | 2025 | Benchmarking | https://arxiv.org/abs/2511.21730 |
| ReMe: Remember Me, Refine Me | 2025 | Dynamic procedural memory | https://arxiv.org/abs/2512.10696 |
| Memory in the Age of AI Agents | 2025 | Comprehensive survey | https://arxiv.org/abs/2512.13564 |
| MACLA: Hierarchical Procedural Memory | 2025 | Bayesian skill selection | https://arxiv.org/abs/2512.18950 |
| AI Meets Brain: Unified Survey | 2025 | Cognitive architecture | https://arxiv.org/abs/2512.23343 |
| The Missing Memory Hierarchy | 2026 | Demand paging for LLMs | https://arxiv.org/abs/2603.09023 |
| Multi-Agent Memory (Comp. Arch.) | 2026 | Multi-agent architectures | https://arxiv.org/abs/2603.10062 |
| VOYAGER | 2023 | Skill learning | https://arxiv.org/abs/2305.16291 |

### Production Systems

| System | Focus | Link |
|--------|-------|------|
| Letta (MemGPT) | Self-editing memory | https://www.letta.com |
| Mem0 | Universal memory layer | https://mem0.ai |
| Zep / Graphiti | Temporal knowledge graph | https://www.getzep.com |
| MemOS | Memory operating system | https://github.com/MemTensor/MemOS |
| ReMe | Memory management kit | https://github.com/agentscope-ai/ReMe |
| Microsoft GraphRAG | Knowledge graph RAG | https://github.com/microsoft/graphrag |
