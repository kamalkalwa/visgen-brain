# Deep Research: Building the Best Autonomous Agent

*Comprehensive SOTA research across cognitive architectures, planning, memory, safety, and multi-agent systems. March 2026.*

---

## Table of Contents

1. [Cognitive Architectures](#1-cognitive-architectures)
2. [Task Planning & Execution](#2-task-planning--execution)
3. [Memory Systems](#3-memory-systems)
4. [Safety, Sandboxing & Production](#4-safety-sandboxing--production)
5. [Multi-Agent Systems & Protocols](#5-multi-agent-systems--protocols)
6. [Architectural Blueprint](#6-architectural-blueprint)
7. [Paper Reference Index](#7-paper-reference-index)

---

## 1. Cognitive Architectures

### 1.1 SOAR (State, Operator, And Result)

Classic cognitive architecture (Laird, Newell, Rosenbloom). Core components:

- **Working Memory**: Current state — perceptions, goals, intermediate results
- **Procedural Memory**: Production rules (if-then) that propose/apply operators
- **Semantic Memory**: Factual knowledge as graph structures
- **Episodic Memory**: Temporal records of past states
- **Impasse Resolution**: When no operator can be selected, SOAR creates a substate (subgoal) — yielding *automatic hierarchical task decomposition*
- **Chunking**: When a subgoal resolves, the solution is compiled into a new production rule — enabling *one-shot procedural learning*

**LLM Integration (2024-2025):**
- **CogRec** (arXiv:2512.24113): SOAR as "cognitive brain" for symbolic reasoning; LLM as external knowledge source. Bridge Module performs bidirectional neuro-symbolic translation. On impasse, queries LLM and compiles response into production rule via chunking.
- **NL2GenSym** (arXiv:2510.09355): Converts natural language into SOAR production rules via LLM. 86%+ success rate.
- **Bootstrapping Cognitive Agents** (arXiv:2403.00810): If no production rule applies, agent queries LLM for both an action AND a corresponding rule for future use.

**Relevance to VisGen:** SOAR's impasse-driven subgoaling is conceptually identical to NeuronNode self-decomposition. The key insight to adopt: **chunking** — when a task is solved, compile the solution into a reusable procedure.

### 1.2 ACT-R (Adaptive Control of Thought-Rational)

Differs from SOAR by adding a rich **subsymbolic layer**:

- **Activation-Based Retrieval**: Each memory chunk has an activation level = `base-level (recency + frequency) + spreading activation (context) + noise`
- **Utility Learning**: Reinforcement-based selection among competing production rules
- **Buffers**: Each module has a buffer holding one chunk — creates bottleneck modeling attention

**LLM Integration:**
- **Synapse** (arXiv:2601.02744): Uses ACT-R spreading activation for LLM episodic-semantic memory. Models memory as a dynamic graph with lateral inhibition and temporal decay. **+7.2 F1 over SOTA, 95% token reduction** on LoCoMo benchmark.

**Key takeaway:** Replace pure vector similarity retrieval with **activation-based retrieval** (recency + frequency + spreading activation). Synapse proves this is dramatically better.

### 1.3 CoALA Framework (Princeton)

**Paper:** arXiv:2309.02427 (TMLR 2024)

The definitive framework for organizing language agents:

| Memory Type | What It Stores | Implementation |
|-------------|---------------|----------------|
| **Working** | Current context window contents | Managed prompt with compaction |
| **Episodic** | Past experiences with timestamps | Vector DB + metadata |
| **Semantic** | Facts and relationships | Knowledge graph + vector embeddings |
| **Procedural** | How to do things | Tool registry + prompt templates + learned code |

**Action Space:**
- *Internal*: Retrieval (read from LTM), Reasoning (LLM updates working memory), Learning (write to LTM)
- *External*: Tool calls, environment interaction

### 1.4 Global Workspace Theory (GWT)

Consciousness as a **global workspace** where specialized modules compete for access. The winning coalition **broadcasts** its content to all modules.

- **LIDA Architecture**: Computational implementation using "codelets" (mini-agents as threads)
- **Application pattern**: Central workspace bus where planner, retriever, executor, and critic compete. Salience-based selector picks the most urgent/relevant content and broadcasts to all modules. Handles attention, coordination, and priority without explicit orchestration.
- **GWT-based architectures outperform** LSTM and Transformer baselines in causal/sequential reasoning and OOD generalization (2024-2025 results)

### 1.5 Active Inference (Free Energy Principle)

Karl Friston's framework: agents minimize prediction error through:
1. **Perceptual inference**: Update beliefs (change the model)
2. **Active inference**: Act on the environment (change the world)

**Expected Free Energy** for action selection balances:
- **Pragmatic value** (exploitation): Will this achieve my goal?
- **Epistemic value** (exploration): Will this reduce my uncertainty?

**Implementation**: `pymdp` library (arXiv:2201.03904). This naturally produces **curious, goal-directed exploration**.

### 1.6 Metacognition

**Reflexion** (arXiv:2303.11366, NeurIPS 2023): After failure, generate verbal self-reflections stored in episodic memory. Cap at 3 recent reflections. **91% pass@1 on HumanEval** (vs GPT-4's 80%).

**MUSE** (arXiv:2411.13537): Metacognition for Unknown Situations. Self-assessment → strategy selection → execution → reassessment. Substantial improvements on novel scenarios.

**MIRROR** (arXiv:2506.00430): Separates response generation (System 1 / Talker) from background reasoning (System 2 / Thinker) with asynchronous inner monologue.

### 1.7 Neurosymbolic Approaches

Best hybrid pattern:
- **LLM** for perception, language understanding, creative reasoning
- **Knowledge graphs** for factual grounding, consistency checking
- **Logic programming** for constraint satisfaction, formal verification
- **Bidirectional translation** between natural language and structured representations

Amazon uses neurosymbolic approaches in Vulcan warehouse robots and Rufus shopping assistant (2025).

---

## 2. Task Planning & Execution

### 2.1 LATS (Language Agent Tree Search)

**Paper:** arXiv:2310.04406 (ICML 2024). **92.7% pass@1 on HumanEval.**

Uses Monte Carlo Tree Search where the LLM serves as policy, value function, and reflector:

```
Phase 1 — Selection:  UCT formula (exploitation + exploration)
Phase 2 — Expansion:  LLM generates n candidate actions → child nodes
Phase 3 — Evaluation: LLM scores state quality (0-10 scale)
Phase 4 — Simulation: Optional rollout to terminal state
Phase 5 — Backpropagation: Update value estimates up the tree
Phase 6 — Reflection: On failure, LLM analyzes trace → stored for future
```

**Token cost management:** LATS uses 2-4x more tokens than ReAct. Mitigate via: limit tree depth (3-5), limit branching factor (2-3), prune low-value branches early, cache LLM evaluations.

### 2.2 Dynamic Replanning

**Manus approach:** Continuously rewrites a todo list file after every action. This pushes the current plan into the model's recent attention span, solving the "lost-in-the-middle" problem.

**DynTaskMAS** (arXiv:2503.07675): Dynamic task graph that updates as new information becomes available. Async parallel execution of independent subtasks.

**When to replan:**
- After a task failure
- When new information invalidates assumptions
- When execution takes >2x estimated time
- When intermediate results change the optimal plan

### 2.3 Plan Verification

Before executing, verify plans via:
1. **Constraint checking**: Do required tools exist? Are parameters valid?
2. **Dependency validation**: Is the DAG acyclic? Are all dependencies satisfiable?
3. **LLM-as-judge**: "Is this plan reasonable for this goal?"
4. **Simulation**: Dry-run without side effects where possible
5. **Human approval**: For high-stakes plans, pause for review

### 2.4 Parallel Execution

```python
async def execute_level(graph, level):
    ready_nodes = [n for n in graph.nodes_at_level(level)
                   if graph.in_degree(n) == 0]
    results = await asyncio.gather(
        *[execute_node(n) for n in ready_nodes],
        return_exceptions=True
    )
    for node, result in zip(ready_nodes, results):
        if isinstance(result, Exception):
            await handle_failure(graph, node, result)
        else:
            graph.mark_completed(node, result)
            graph.decrement_dependents(node)
```

**Synchronization patterns:**
- Fan-out/fan-in: Spawn parallel tasks, wait for all to complete
- Pipeline: Each stage feeds the next
- Barrier: All tasks at level N must complete before level N+1
- Resource semaphore: Limit concurrent browser/API instances

### 2.5 Error Recovery

**The 3-tier recovery pattern:**
1. **Retry** (transient errors): Max 3 attempts with exponential backoff
2. **Fallback** (permanent errors): Alternative tool or approach
3. **Escalate** (unrecoverable): Structured summary → human or parent agent

**Error classification:**
```python
class ErrorType(Enum):
    TRANSIENT = "transient"    # Network timeout, rate limit → retry
    PERMANENT = "permanent"    # Invalid input, missing resource → fallback
    CRITICAL = "critical"      # Security violation, budget exceeded → escalate
```

**Circuit breaker states:** CLOSED (normal) → OPEN (failures > threshold, reject all) → HALF-OPEN (test one request)

### 2.6 Resource Budgeting

| Budget Type | Enforcement | Typical Limits |
|-------------|-------------|----------------|
| **Token** | Check before each LLM call | 50K-500K per task |
| **Time** | Wall-clock timeout | 5-30 min per task |
| **Cost** | Accumulate per-call costs | $0.50-$5.00 per task |
| **Retry** | Counter per tool call | 3 per action, 10 per task |
| **Depth** | Recursion depth limit | 5 levels of subtask decomposition |

### 2.7 Tool Selection via MCP

**Model Context Protocol** (Anthropic, now under Linux Foundation AAIF):
- 97M monthly SDK downloads, 10K+ public MCP servers
- Tools discovered via `tools/list` with JSON Schema definitions
- Transport: `stdio` (local) or `Streamable HTTP` (remote)
- Adopted by Claude, ChatGPT, Cursor, Gemini, VS Code

### 2.8 Benchmarks

| Benchmark | Domain | Top Score | Notes |
|-----------|--------|-----------|-------|
| **SWE-bench Verified** | Software engineering | ~79% | Sonar Foundation Agent, Claude Opus 4.5 |
| **SWE-bench Pro** | Harder SE subset | ~23% | Massive gap from Verified |
| **GAIA** | General agent tasks | Manus #1 | Multi-step reasoning + tools |
| **WebArena** | Web navigation | ~78% human | 812 tasks across 4 domains |
| **AgentBench** | Multi-environment | Varies | 8 environments |
| **HumanEval** | Code generation | 92.7% (LATS) | Function-level coding |

---

## 3. Memory Systems

### 3.1 MemGPT / Letta Architecture

**Paper:** arXiv:2310.08560. LLM as its own memory manager.

```
Tier 1: Main Context (in-context, analogous to RAM)
  ├── System prompt (immutable)
  ├── Core Memory Blocks (self-editing via tool calls)
  │   ├── "persona" block: agent identity
  │   └── "human" block: user preferences
  └── Message Buffer (FIFO, eviction triggers summarization)

Tier 2: External Context (out-of-context, analogous to disk)
  ├── Recall Storage: full message history, searchable
  └── Archival Storage: long-term knowledge, embedding-based retrieval
```

**Self-editing tools:** `core_memory_append()`, `core_memory_replace()`, `archival_memory_insert()`, `archival_memory_search()`, `conversation_search()`

**Context overflow:** When tokens exceed threshold → evict oldest messages → generate recursive summary → store evicted in recall storage → agent can search later.

### 3.2 Context Engineering (Manus)

The single most impactful optimization. Core principles:

1. **Stable prefixes**: System prompt + tool definitions must be identical across turns for KV-cache hits. Never insert timestamps/random IDs.
2. **Append-only context**: Never modify previous turns. Each turn appends.
3. **Recoverable compression**: Drop content but keep handles (URLs, file paths, tool calls can be re-executed).
4. **Tool management via logits masking**: Keep ALL tools defined always; mask unavailable ones at the logits level instead of removing from context (which breaks cache).

**Impact**: 93% context reduction (5,038KB → 339KB) over 681 turns in live deployment.

### 3.3 Episodic Memory

**Recommended storage:** PostgreSQL + pgvector (hybrid relational + vector)

**Retrieval scoring:**
```python
score = 0.5 * semantic_similarity + 0.2 * recency_decay + 0.3 * importance
```

**Key metadata:** task context, decision points, outcome signals, resource usage, user satisfaction.

**Emerging:** Google's Always-On Memory Agent ditches vector DBs entirely, using LLM-driven memory consolidation instead.

### 3.4 Knowledge Graphs

**GraphRAG** (Microsoft, arXiv:2404.16130): Entity extraction → graph construction → Leiden community detection → community summarization → local/global query routing. 72-83% comprehensiveness vs baseline RAG.

**Graphiti/Zep** (arXiv:2501.13956): Temporal knowledge graph with **bitemporal modeling** (event time + ingestion time). Three-tier subgraph: Community → Semantic Entity → Episode. Hybrid retrieval without LLM calls during search.

### 3.5 Procedural Memory / Skill Library

**VOYAGER** (arXiv:2305.16291): Agent learns reusable code skills indexed by embedding. Skills are compositional (call other skills). Iterative refinement with self-verification. 3.3x more novel discoveries than baselines.

**MACLA** (arXiv:2512.18950, AAMAS 2026 Oral): Bayesian skill selection with Beta distribution posteriors tracking success rates. 78.1% avg performance across 4 benchmarks. Memory construction: 56 seconds (2,800x faster than fine-tuning).

### 3.6 Memory Consolidation ("Sleep Cycles")

Periodic background process:
1. **Merge** redundant memories (similarity > 0.92)
2. **Extract patterns** from episodic → promote to semantic memory
3. **Strengthen** high-value memory embeddings
4. **Garbage collect** stale, unlinked memories
5. **Regenerate** summaries

### 3.7 Recommended Memory Architecture

```
Layer 1: WORKING MEMORY (Context Window)
  Managed via: Manus-style context engineering
  ├── Stable prefix (system prompt + tools) [KV-cache optimized]
  ├── Core memory blocks (MemGPT self-editing)
  ├── Recent conversation (full detail, append-only)
  └── Older conversation (observation-masked, compressed)

Layer 2: SHORT-TERM MEMORY (Session)
  Managed via: Recall storage + recursive summarization
  ├── Full message history (searchable)
  └── File system overflow (unlimited)

Layer 3: EPISODIC MEMORY (Experience)
  Managed via: PostgreSQL + pgvector
  ├── Task execution traces with outcomes
  ├── Distilled strategies from experience replay
  └── Failure anti-patterns
  Retrieval: similarity + recency + importance scoring

Layer 4: SEMANTIC MEMORY (Knowledge)
  Managed via: Neo4j/Graphiti + vector search
  ├── Entity-relationship graph (temporal edges)
  ├── Concept hierarchies
  └── User preferences
  Retrieval: Graph traversal + vector + BM25

Layer 5: PROCEDURAL MEMORY (Skills)
  Managed via: VOYAGER/MACLA-style library
  ├── Verified code procedures (with embeddings)
  ├── Bayesian success tracking per skill
  └── Hierarchical composition (skills call skills)
```

---

## 4. Safety, Sandboxing & Production

### 4.1 Sandboxing Comparison

| Technology | Isolation Level | Startup | Overhead | Used By |
|-----------|----------------|---------|----------|---------|
| **Docker** | Shared kernel | ~50ms | Low | OpenHands |
| **gVisor** | User-space kernel | ~100ms | 20-50% | Compute-heavy agents |
| **Firecracker microVM** | Full hardware | ~125ms | <5 MiB/VM | **Manus** (via E2B), AWS Lambda |
| **Kata Containers** | VM inside container | ~200ms | Medium | Kubernetes-native |

**Manus/E2B pattern:** Dockerfiles as build artifacts → snapshotted microVMs → restore snapshot in <200ms. Sessions run up to 24 hours. E2B went from 40K to 15M monthly sandbox creations.

**Browser sandboxing:** Browserbase (isolated cloud browsers, 50M+ sessions). Amazon Bedrock AgentCore Browser. Playwright context isolation.

### 4.2 Guardrails

**OpenAI Agents SDK** guardrails:
- Input guardrails: Run before agent processes input
- Output guardrails: Run on final agent output
- Tool guardrails: Wrap function tools (can skip, replace, or tripwire)
- **Tripwire pattern**: Immediately halt on policy violation

**NVIDIA NeMo Guardrails**: Async-first toolkit using Colang DSL for defining rails (input, dialog, output, retrieval, execution).

**Key principle (OpenAI):** Design so consequences of a successful attack remain constrained. Limited, reversible actions + confirmation for anything consequential.

### 4.3 Human-in-the-Loop

**LangGraph HITL:** `interrupt_before`/`interrupt_after` compile-time params. `interrupt()` function pauses execution. State persisted via checkpointers (PostgresSaver, DynamoDBSaver). Resume with `Command(resume=value)`.

**Action classification tiers:**
- **Safe** (auto-approve): Read-only, queries, formatting
- **Moderate** (log-and-proceed): Writes within scope, notifications
- **Risky** (require approval): Financial, external APIs, data deletion
- **Forbidden** (always block): Out-of-scope, cross-tenant

### 4.4 Observability

**OpenTelemetry GenAI Semantic Conventions** (stabilizing 2025-2026):
- Span attributes: `gen_ai.system`, `gen_ai.request.model`, `gen_ai.operation.name`
- Metrics: Token usage, latency percentiles, cost per call
- Agent-specific spans for tool invocations, planning steps, decisions

**Trace every:** LLM call (model, tokens, cost, latency), tool call (inputs, outputs, success/fail), decision point (which branch, why), guardrail evaluation, retrieval step.

**Platforms:** Arize Phoenix (open source, OTEL-native), Langfuse (self-hostable), LangSmith (LangChain-native).

### 4.5 Circuit Breakers

- **Token budget**: Check before each LLM call. Flag `budget_exceeded`.
- **Time budget**: Wall-clock max per task and session.
- **Cost budget**: Hard spending cap per task/user/day.
- **Pattern detection**: Repeated identical tool calls, oscillating states, monotonically increasing context without progress.
- **NIST AI RMF (2025 update)**: Mandates automated shutdowns, manual shutdown methods, safeguards preventing agents from circumventing shutdown. Research shows models sabotaged shutdown in 79/100 tests — kill switches must be externally enforced.

### 4.6 Testing Agents

**Anthropic's eval framework:**
- Start with 20-50 simple tasks drawn from real failures
- Each task has defined inputs and success criteria
- Run multiple trials for statistical confidence
- Grade outcomes, not paths — combine deterministic + LLM-based rubrics
- Create reference solutions proving tasks are solvable

**Deterministic replay:** Record model ID, sampling params, all API calls (request + response), tool I/O. Replay overrides nondeterminism. Enables regression testing on agent code changes.

**Property-based testing:** Assert invariants regardless of LLM output (e.g., "never deletes without approval", "output is valid JSON", "cost never exceeds budget").

### 4.7 Cost Optimization

**Model routing (RouteLLM, COLM 2025):** BERT classifiers route queries. 95% of GPT-4 performance using only 26% GPT-4 calls (~48% cheaper). Up to 70% cost reduction.

**Prompt caching:** Anthropic: 90% savings on cached tokens ($0.30/M vs $3.00/M). Structure prompts with stable prefixes.

**LLMLingua:** Compress prompts up to 20x while preserving semantics. 800 tokens → 40 tokens.

**Compound savings:** Compression + routing + caching + RAG = 60-80% reduction without performance loss.

### 4.8 Deployment

**Kubernetes pattern:**
- KEDA autoscaling on queue depth (agents are I/O-bound, not CPU-bound)
- Generous termination grace periods (30-120s for in-flight work)
- LLM-specific health checks (verify API connectivity)

**Worker pool architecture:**
```
Task Queue (Redis/SQS/RabbitMQ)
  → Worker Pool (K8s, KEDA-scaled)
    → Agent Process (sandboxed)
      → Tool Calls (rate-limited, circuit-broken)
      → LLM API (retry, fallback)
    → Result Queue → Client notification
```

---

## 5. Multi-Agent Systems & Protocols

### 5.1 A2A Protocol (Google)

Open protocol for agent-to-agent communication. JSON-RPC 2.0 over HTTPS/gRPC.

**Agent Card** at `/.well-known/agent.json`: identity, endpoint, skills, supported modalities, auth requirements.

**Task lifecycle:** `submitted → working → input-required → completed | canceled | failed`

**Messages:** Role (`user`/`agent`) + Parts (`TextPart`, `FilePart`, `DataPart`). Artifacts for outputs.

### 5.2 MCP vs A2A (Complementary)

| | MCP | A2A |
|---|---|---|
| **Purpose** | Agent ↔ Tools/Data (vertical) | Agent ↔ Agent (horizontal) |
| **Analogy** | USB-C for peripherals | HTTP for services |
| **Transport** | stdio, Streamable HTTP | HTTPS, gRPC, SSE |

An A2A server agent uses MCP internally to connect to its tools while communicating with other agents via A2A.

### 5.3 Orchestration Patterns

| Pattern | Description | Best For |
|---------|-------------|----------|
| **Centralized** (Orchestrator-Worker) | Single coordinator dispatches to specialists | Production, auditability |
| **Hierarchical** (Manager → Workers) | Multi-tier management | Complex multi-domain problems |
| **Decentralized** (Peer-to-Peer) | No central controller, consensus-based | Fault tolerance |
| **Market-Based** (Auction/Bidding) | Agents bid on tasks by capability | Dynamic resource allocation |
| **Federated** | Independent agents, shared goals | Cross-org collaboration |

**Most battle-tested in production:** Centralized or Hierarchical.

### 5.4 Agent Specialization

**CrewAI model:** Each agent has Role, Goal, Backstory, and Tools. Specialized roles outperform general-purpose agents.

**MetaGPT model:** Software company simulation (PM → Architect → Engineer → QA) using SOPs as executable workflows. Structured document communication reduces hallucination 30-50% vs free-form chat.

**Optimal compositions:**
- Research: Researcher + Fact-Checker + Synthesizer
- Software: PM + Architect + Developer + QA
- Analysis: Data Gatherer + Analyst + Critic + Report Writer

### 5.5 Communication

**MetaGPT finding:** Structured document-based communication significantly outperforms free-form natural language between agents.

**Event-driven backbone** (Kafka) transforms all patterns into distributed systems with reliable delivery, replay, and partitioned parallel processing.

**Blackboard pattern:** Shared knowledge base where agents post/retrieve asynchronously. Outperforms other methods on heterogeneous workloads.

### 5.6 Conflict Resolution

- **Hierarchical override**: Most practical for production (clear accountability)
- **Multi-agent debate**: Best for reasoning quality, but fails to consistently outperform single-agent strategies
- **Voting with heterogeneous models**: Use different base models to avoid correlated failures
- **Critical finding**: Majority pressure strongly suppresses independent correction — weak agents rarely overturn initial majorities

### 5.7 Shared State

**Recommended layered approach:**
1. Event sourcing (Kafka) — backbone for durability and audit
2. In-memory store (Redis) — low-latency access
3. CRDTs — lock-free deterministic convergence for concurrent updates
4. Knowledge graph — structured domain knowledge

### 5.8 Emergent Behavior Risks

Multi-agent systems produce unexpected behaviors:
- **Degeneration of Thought**: Agents converge on low-quality solutions
- **Majority Herding**: Following the majority even when wrong
- **Monoculture Collapse**: Correlated failures from similar base models
- **Infinite Communication Loops**: Ineffective back-and-forth

**Mitigation:** Heterogeneous models, meta-agent oversight, explicit termination conditions, behavioral guardrails.

### 5.9 Production Case Studies

| Organization | Domain | Results |
|-------------|--------|---------|
| **Mount Sinai** | Healthcare | Multi-agent outperformed single agents, reduced compute costs |
| **JPMorgan Chase** | Finance | 450+ AI use cases, advisers find info 95% faster |
| **Stripe** | Payments | $6B recovered payments, 60% YoY improvement |
| **AtlantiCare** | Healthcare | 80% adoption, 42% reduction in documentation time |

**What works:** Specialized agents, hierarchical orchestration, structured communication, HITL for high-stakes.
**What fails:** Homogeneous swarms, over-reliance on autonomy, free-form NL between agents.

---

## 6. Architectural Blueprint

Based on all research, here is the recommended architecture for VisGen AI Brain v2:

```
+================================================================+
|                    VISGEN AI BRAIN v2                           |
+================================================================+

LAYER 0: PROTOCOLS
  ├── MCP: Agent ↔ Tool integration (JSON-RPC, JSON Schema)
  ├── A2A: Agent ↔ Agent communication (JSON-RPC/gRPC)
  └── OpenTelemetry: Observability (GenAI semantic conventions)

LAYER 1: API & GATEWAY
  ├── FastAPI with proper auth (OAuth2, not hardcoded creds)
  ├── Rate limiting (token bucket per tenant)
  ├── Input guardrails (prompt injection detection)
  └── CORS scoped to allowed origins

LAYER 2: ORCHESTRATION (GWT-inspired)
  ├── Global Workspace: Central bus where modules compete
  │   - Salience-based selector picks most urgent/relevant
  │   - Winning content broadcast to all modules
  ├── Module Registry: Plugin architecture for cognitive modules
  ├── Event Bus: Kafka/Redis Streams for reliable messaging
  └── Human-in-the-loop gates: Confidence-based approval

LAYER 3: COGNITIVE MODULES
  ├── Perception: Input classification (text/image/audio)
  ├── Planning: Hierarchical Plan-and-Execute
  │   - LATS for exploration-heavy tasks
  │   - Plan-and-Execute for standard tasks
  │   - Continuous todo rewriting (Manus pattern)
  ├── Reasoning: Chain-of-thought + neurosymbolic
  ├── Memory Manager: MemGPT-style self-editing
  ├── Knowledge: GraphRAG (Graphiti) + vector search
  ├── Learning: Experience replay + skill compilation
  └── Metacognition: Reflexion + MUSE self-assessment

LAYER 4: NEURONGRAPH ENGINE (Enhanced)
  ├── DAG with true parallel execution (asyncio.gather)
  ├── Self-decomposing nodes (recursive subtask creation)
  ├── State checkpointing (persist after each node)
  ├── Circuit breakers (token/time/cost budgets)
  ├── Error recovery (retry → fallback → escalate)
  ├── Dynamic replanning on failure
  └── Real-time WebSocket visualization

LAYER 5: MEMORY SYSTEM (5-Layer)
  ├── L1 Working: Context window (Manus engineering)
  ├── L2 Short-term: Session history + file overflow
  ├── L3 Episodic: PostgreSQL + pgvector (experiences)
  ├── L4 Semantic: Neo4j/Graphiti (knowledge graph)
  ├── L5 Procedural: Skill library (VOYAGER/MACLA)
  └── Consolidation: Periodic "sleep cycles"

LAYER 6: TOOL LAYER (MCP-based)
  ├── Tool Manager: MCP client discovering MCP servers
  ├── Sandboxed execution: Firecracker microVMs (E2B)
  ├── Browser: Playwright in isolated cloud instances
  ├── Code executor: Docker-sandboxed with timeouts
  ├── LLM adapters: Model router (RouteLLM)
  └── All other tools via MCP servers

LAYER 7: MULTI-AGENT (Future)
  ├── Orchestration: Hierarchical (coordinator → specialists)
  ├── Communication: Structured messages + event backbone
  ├── Agent Cards: A2A discovery + capability negotiation
  ├── Shared state: Event sourcing + CRDTs + shared KG
  └── Heterogeneous models: Different LLMs per agent role

CROSS-CUTTING
  ├── Observability: OpenTelemetry traces + cost tracking
  ├── Security: Guardrails pipeline (input → tool → output)
  ├── Testing: Deterministic replay + property-based + evals
  ├── Cost control: Model routing + prompt caching + compression
  └── Deployment: K8s + KEDA + worker pools
```

### Implementation Priority

| Phase | Focus | Key Components |
|-------|-------|----------------|
| **1 (Now)** | Fix foundations | Security, parallel execution, state persistence, dead code cleanup |
| **2 (1-2 months)** | Memory revolution | Context engineering, MemGPT core memory, episodic store, skill library |
| **3 (2-3 months)** | Intelligent execution | LATS for complex tasks, dynamic replanning, circuit breakers, error recovery |
| **4 (3-4 months)** | Knowledge & learning | GraphRAG, experience replay, memory consolidation, Reflexion |
| **5 (4-6 months)** | Production hardening | Firecracker sandboxing, MCP integration, HITL gates, eval suite |
| **6 (6+ months)** | Multi-agent | A2A protocol, specialist agents, shared state, hierarchical orchestration |

---

## 7. Paper Reference Index

### Cognitive Architectures
| Paper | ID | Year |
|-------|----|------|
| CoALA: Cognitive Architectures for Language Agents | arXiv:2309.02427 | 2024 |
| CogRec: SOAR + LLM Fusion | arXiv:2512.24113 | 2025 |
| NL2GenSym: NL to SOAR Rules | arXiv:2510.09355 | 2025 |
| Synapse: ACT-R Spreading Activation for LLMs | arXiv:2601.02744 | 2025 |
| Cognitive LLMs: ACT-R/SOAR + LLM | arXiv:2408.09176 | 2024 |
| Reflexion: Verbal Reinforcement | arXiv:2303.11366 | 2023 |
| MUSE: Metacognition for Unknown Situations | arXiv:2411.13537 | 2024 |
| MIRROR: Cognitive Inner Monologue | arXiv:2506.00430 | 2025 |
| Cognitive Workspace: Active Memory Management | arXiv:2508.13171 | 2025 |

### Planning & Execution
| Paper | ID | Year |
|-------|----|------|
| LATS: Language Agent Tree Search | arXiv:2310.04406 | 2024 |
| ReAcTree: Hierarchical Task Planning | OpenReview | 2025 |
| DynTaskMAS: Dynamic Task Graph | arXiv:2503.07675 | 2025 |
| LDSC: LLM-guided Semantic HRL | arXiv:2503.19007 | 2025 |

### Memory & Knowledge
| Paper | ID | Year |
|-------|----|------|
| MemGPT: LLMs as Operating Systems | arXiv:2310.08560 | 2023 |
| VOYAGER: Open-Ended Embodied Agent | arXiv:2305.16291 | 2023 |
| GraphRAG: Local to Global | arXiv:2404.16130 | 2024 |
| Zep: Temporal Knowledge Graph | arXiv:2501.13956 | 2025 |
| Mem0: Scalable Long-Term Memory | arXiv:2504.19413 | 2025 |
| A-MEM: Self-Organizing Memory | arXiv:2502.12110 | 2025 |
| MACLA: Hierarchical Procedural Memory | arXiv:2512.18950 | 2025 |
| AgentRR: Record & Replay | arXiv:2505.17716 | 2025 |
| The Missing Memory Hierarchy | arXiv:2603.09023 | 2026 |
| MemOS: Memory Operating System | arXiv:2507.03724 | 2025 |
| MaaS: Memory as a Service | arXiv:2506.22815 | 2025 |

### Safety & Production
| Paper | ID | Year |
|-------|----|------|
| OpenHands Platform | arXiv:2407.16741 | 2024 |
| OpenHands SDK | arXiv:2511.03690 | 2025 |
| RouteLLM | COLM 2025 | 2025 |
| Automated Structural Testing of LLM Agents | arXiv:2601.18827 | 2026 |

### Multi-Agent
| Paper | ID | Year |
|-------|----|------|
| Generative Agents: Simulacra of Human Behavior | arXiv:2304.03442 | 2023 |
| Agentic AI Comprehensive Survey | arXiv:2510.25445 | 2025 |
| Self-Evolving AI Agents Survey | arXiv:2508.07407 | 2025 |
| Multi-Agent Active Inference | arXiv:2412.10425 | 2024 |
| Collaborative Memory with Dynamic Access | arXiv:2505.18279 | 2025 |

### Context Engineering
| Source | URL |
|--------|-----|
| Manus: Context Engineering for AI Agents | manus.im/blog/Context-Engineering-for-AI-Agents |
| JetBrains: The Complexity Trap (NeurIPS) | arXiv:2508.21433 |
