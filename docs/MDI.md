# Master Design & Implementation (MDI)

*VisGen AI Brain v2 — Complete Execution Plan*
*Created: March 2026 | Status: Ready for Execution*

---

## How to Use This Document

This MDI is the **single source of truth** for transforming VisGen AI Brain from its current state into a production-grade autonomous agent framework. Each phase is self-contained with:

- **Context** — Why this work matters and what research validates it
- **Current State** — What exists today (with exact file:line references)
- **Target State** — What "done" looks like
- **Steps** — Ordered, actionable implementation tasks
- **Validation** — How to verify the work is correct
- **Dependencies** — What must be done first

Phases are ordered by dependency and impact. **Do not skip phases** — each builds on the previous.

---

## Table of Contents

- [Phase 0: Critical Fixes (Blocks Everything)](#phase-0-critical-fixes)
- [Phase 1: Code Hygiene & Dead Code Removal](#phase-1-code-hygiene)
- [Phase 2: LLM Abstraction Layer](#phase-2-llm-abstraction)
- [Phase 3: Parallel Execution Engine](#phase-3-parallel-execution)
- [Phase 4: State Persistence & Recovery](#phase-4-state-persistence)
- [Phase 5: Error Handling & Circuit Breakers](#phase-5-error-handling)
- [Phase 6: Context Engineering & Working Memory](#phase-6-context-engineering)
- [Phase 7: Memory Architecture (5-Layer System)](#phase-7-memory-architecture)
- [Phase 8: Human-in-the-Loop](#phase-8-human-in-the-loop)
- [Phase 9: Guardrails & Safety](#phase-9-guardrails)
- [Phase 10: Tool Sandboxing & MCP Integration](#phase-10-sandboxing)
- [Phase 11: Observability & Tracing](#phase-11-observability)
- [Phase 12: Testing Infrastructure](#phase-12-testing)
- [Phase 13: Multi-Agent Foundation](#phase-13-multi-agent)
- [Phase 14: Skill Library & Procedural Memory](#phase-14-skill-library)
- [Phase 15: Benchmarking & Evaluation](#phase-15-benchmarking)
- [Appendix A: Architecture Reference](#appendix-a)
- [Appendix B: Technology Decisions](#appendix-b)
- [Appendix C: Paper References](#appendix-c)

---

<a id="phase-0-critical-fixes"></a>
## Phase 0: Critical Fixes (Blocks Everything)

**Timeline:** Day 1 — Must complete before any other work
**Impact:** Security, Correctness
**Research Context:** OWASP Top 10; every production framework (OpenHands, Manus) treats security as prerequisite

### 0.1 Rotate Exposed API Keys

**Current State:** Real API keys committed to `.env` (lines 7-11) and persisted in git history permanently.

**Steps:**
1. Revoke all existing API keys immediately:
   - OpenAI API key
   - Google Gemini API key
   - LangSmith API key
   - Any other keys in `.env`
2. Generate new keys from each provider's dashboard
3. Store new keys in a `.env.local` file (never committed)
4. Verify `.env` is in `.gitignore` — if not, add it:
   ```
   .env
   .env.local
   .env.production
   ```
5. Create `.env.example` with placeholder values for documentation:
   ```env
   OPENAI_API_KEY=sk-your-key-here
   GOOGLE_API_KEY=your-key-here
   LANGSMITH_API_KEY=your-key-here
   JWT_SECRET_KEY=generate-a-secure-random-string
   MONGODB_URI=mongodb://localhost:27017
   RABBITMQ_URL=amqp://guest:guest@localhost:5672/
   ```
6. Run `git filter-branch` or `BFG Repo-Cleaner` to remove keys from git history (optional but recommended)

**Validation:** `grep -r "sk-" . --include="*.py" --include="*.env"` returns zero results

---

### 0.2 Fix Authentication & CORS

**Current State:**
- `api_gateway.py:28` — JWT secret has insecure default: `SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key")`
- `api_gateway.py:99` — Hardcoded test credentials: `testuser:testpassword`
- `api_gateway.py:19-25` — CORS allows all origins with credentials

**Steps:**
1. Remove default JWT secret — require it from environment:
   ```python
   SECRET_KEY = os.environ["JWT_SECRET_KEY"]  # Fail loudly if not set
   ```
2. Remove hardcoded credentials at line 99. Replace with proper user store:
   ```python
   # Use environment variable or database lookup
   async def authenticate_user(username: str, password: str) -> bool:
       # TODO: Replace with database-backed auth
       stored_hash = os.getenv(f"AUTH_USER_{username.upper()}")
       if not stored_hash:
           return False
       return verify_password(password, stored_hash)
   ```
3. Restrict CORS to specific origins:
   ```python
   allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
   allow_methods=["GET", "POST"],
   allow_headers=["Authorization", "Content-Type"],
   ```

**Validation:** Application refuses to start without `JWT_SECRET_KEY` set. CORS preflight from unknown origin returns 403.

---

### 0.3 Fix Critical Runtime Bugs

**Current State:** Multiple bugs prevent the application from functioning:

| Bug | Location | Issue |
|-----|----------|-------|
| Orchestrator not initialized | `api_gateway.py:14,55` | Import and init are commented out |
| Wrong parameter type | `api_gateway.py:113` | `request.message` passed instead of `TaskRequest` |
| Missing import | `main.py:62` | `uvicorn` used before import |
| Duplicate field | `data_models.py:98,110` | `supported_types` defined twice |
| Undefined variable | `neuron_graph.py:760` | `dependent_nodes` used before assignment |
| Type hint compatibility | `neuron_graph.py:644` | `list[str]` requires Python 3.9+ |

**Steps:**
1. **`api_gateway.py`** — Uncomment orchestrator import (line 14) and initialization (line 55), or implement a proper startup lifecycle
2. **`api_gateway.py:113`** — Fix the chat endpoint:
   ```python
   # Before (broken):
   response = create_task(request.message, current_user)
   # After (fixed):
   task_request = TaskRequest(data=request.message)
   response = create_task(task_request, current_user)
   ```
3. **`main.py`** — Move `import uvicorn` to top-level imports
4. **`data_models.py`** — Remove the duplicate `supported_types` field at line 110
5. **`neuron_graph.py:760`** — Fix variable reference order in `_update_dependent_nodes()`
6. **`neuron_graph.py:644`** — Change `list[str]` to `List[str]` with proper typing import

**Validation:** Application starts without errors. All endpoints return valid responses.

---

### 0.4 Add Tool Parameter Validation

**Current State:** `tool_manager.py:533-555` passes LLM-generated parameters directly to tools. `tools/file.py` has no path sanitization.

**Steps:**
1. Add input validation to `ToolManager.execute()`:
   ```python
   def validate_tool_params(tool_name: str, params: dict) -> dict:
       """Sanitize and validate tool parameters before execution."""
       if "path" in params or "file_path" in params:
           path = params.get("path") or params.get("file_path")
           # Resolve and check against allowed base directory
           resolved = os.path.realpath(path)
           if not resolved.startswith(ALLOWED_BASE_DIR):
               raise ValueError(f"Path traversal blocked: {path}")
       return params
   ```
2. Add path sanitization to `tools/file.py` — all operations must resolve paths and check against an allowed workspace directory
3. Add parameter schema validation per tool using Pydantic models

**Validation:** Attempting to read `/etc/passwd` via file tool raises `ValueError`. Path traversal (`../../etc/passwd`) is blocked.

---

<a id="phase-1-code-hygiene"></a>
## Phase 1: Code Hygiene & Dead Code Removal

**Timeline:** Day 2-3
**Impact:** Developer velocity, reduced cognitive overhead
**Depends on:** Phase 0

### 1.1 Remove Dead Code

**Steps:**
1. **`data_models.py:331-877`** — Delete 547 lines of commented-out NeuronGraph code. This is the old architecture preserved "just in case" — git history serves that purpose.
2. **`main.py:7-56`** — Remove the disabled import tracking code (49 lines). It's disabled at line 44 (`disable_import_tracking()`) and serves no purpose.
3. **`planning.py:182-208`** — Remove the first commented-out prompt. Keep only the active prompt (lines 211-258).
4. **`planning.py:305-352`** — Deduplicate the review prompt. Extract shared prompt content into a single function:
   ```python
   def build_planning_prompt(task: str, context: dict, mode: str = "plan") -> str:
       """Single source of truth for planning prompts."""
       base = f"You are an expert task planner..."
       if mode == "review":
           base += "\nReview and validate the following plan..."
       return base
   ```

**Validation:** `wc -l data_models.py` shows ~414 lines (down from 961). `grep -c "^#" planning.py` shows minimal commented lines.

---

### 1.2 Consolidate Duplicate Implementations

**Current State:** Two competing web browser implementations:
- `tools/web_browser.py` (46.1 KB)
- `tools/web_browser1.py` (38.9 KB)

**Steps:**
1. Determine which implementation is actively used by checking imports:
   ```bash
   grep -r "web_browser" integration/ tools/ --include="*.py"
   ```
2. Keep the active implementation, rename to `tools/browser.py`
3. Archive the inactive one (delete it — git has history)
4. Update all imports across the codebase
5. Fix the known bug in `web_browser1.py:205` — missing `await`
6. Fix resource leak in `web_browser1.py:1016-1020` — `finally: pass` should properly close browser:
   ```python
   finally:
       if self.browser:
           await self.browser.close()
       if self.playwright:
           await self.playwright.stop()
   ```

**Validation:** Only one browser tool file exists. All browser-related tests pass. No Chromium process leaks after tool execution.

---

### 1.3 Organize Project Structure

**Target directory structure:**
```
visgen-ai-brain/
├── src/
│   ├── __init__.py
│   ├── main.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── gateway.py          # FastAPI app + routes
│   │   └── models.py           # Request/Response schemas
│   ├── core/
│   │   ├── __init__.py
│   │   ├── neuron_graph.py     # NeuronGraph engine
│   │   ├── neuron_node.py      # NeuronNode (extracted)
│   │   ├── neuron_agent.py     # NeuronAgent (extracted)
│   │   └── data_models.py      # Core data models
│   ├── cognitive/
│   │   ├── __init__.py
│   │   ├── perception.py
│   │   ├── reasoning.py
│   │   ├── planning.py
│   │   ├── memory.py
│   │   ├── knowledge.py
│   │   └── learning.py
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── factory.py          # get_llm() factory (Phase 2)
│   │   ├── base.py             # Abstract LLM interface
│   │   └── providers/
│   │       ├── gemini.py
│   │       ├── openai.py
│   │       └── anthropic.py
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── manager.py          # ToolManager
│   │   ├── base.py             # Abstract tool base
│   │   ├── browser.py          # Consolidated browser tool
│   │   ├── file.py
│   │   ├── code.py
│   │   ├── database.py
│   │   ├── desktop.py
│   │   ├── email.py
│   │   └── search.py
│   ├── memory/                  # Phase 7
│   │   └── ...
│   └── infrastructure/
│       ├── __init__.py
│       ├── message_bus.py       # RabbitMQ
│       └── websocket.py        # WebSocket server
├── tests/                       # Phase 12
│   ├── unit/
│   ├── integration/
│   └── conftest.py
├── docs/
├── docker/
├── .env.example
├── .gitignore
├── requirements.txt
└── pyproject.toml
```

**Steps:**
1. Create `src/` directory with subdirectories
2. Move files incrementally — one module at a time
3. Update all imports after each move
4. Verify application starts after each move
5. Add `pyproject.toml` for modern Python packaging

**Note:** This restructuring can be done incrementally across phases. Start with `src/core/` and `src/api/` in this phase, do the rest as each phase introduces new code.

**Validation:** `python -m src.main` starts successfully. All existing functionality works.

---

<a id="phase-2-llm-abstraction"></a>
## Phase 2: LLM Abstraction Layer

**Timeline:** Days 4-5
**Impact:** Maintainability, cost optimization (enables model routing later)
**Depends on:** Phase 1
**Research Context:** Every production framework uses adapter pattern. Tight LLM coupling currently requires changing 6+ files to swap models. RouteLLM achieves 48% cost reduction via routing.

### Current State

LLM calls are scattered across at least 6 files with direct provider SDK usage:
- `integration/planning.py` — `gemini_api_wrapper_json()` hardcoded
- `tools/web_browser.py` — Direct Gemini calls
- `tools/web_browser1.py` — Direct Gemini calls
- `tools/web_voyager.py` — Direct Gemini calls
- `integration/prompt_engine.py` — Provider-specific code
- Various tool files (`chatgpt.py`, `anthropic.py`, `gemini.py`)

### Target State

A single `get_llm(purpose)` factory that returns the right model based on configuration:

```python
# src/llm/factory.py

from enum import Enum
from src.llm.base import BaseLLM

class LLMPurpose(Enum):
    PLANNING = "planning"           # Complex reasoning → powerful model
    TOOL_SELECTION = "tool_select"  # Classification → fast/cheap model
    CODE_GENERATION = "code_gen"    # Code → code-specialized model
    SUMMARIZATION = "summarize"     # Text compression → mid-tier model
    EVALUATION = "evaluate"         # Judging outputs → powerful model
    EXTRACTION = "extract"          # Structured extraction → cheap model
    DEFAULT = "default"

class LLMConfig:
    """Loaded from config file or environment."""
    model_routing: dict[LLMPurpose, str]  # purpose → model_id
    fallback_model: str
    temperature_defaults: dict[LLMPurpose, float]
    max_tokens_defaults: dict[LLMPurpose, int]

def get_llm(purpose: LLMPurpose = LLMPurpose.DEFAULT) -> BaseLLM:
    """Factory that returns the right LLM for the job."""
    config = load_config()
    model_id = config.model_routing.get(purpose, config.fallback_model)
    provider = detect_provider(model_id)  # "gemini-2.0-flash" → GeminiProvider
    return provider(
        model=model_id,
        temperature=config.temperature_defaults.get(purpose, 0.7),
        max_tokens=config.max_tokens_defaults.get(purpose, 4096),
    )
```

### Steps

1. Create `src/llm/base.py` — Abstract base class:
   ```python
   class BaseLLM(ABC):
       @abstractmethod
       async def generate(self, prompt: str, **kwargs) -> str: ...

       @abstractmethod
       async def generate_json(self, prompt: str, schema: dict, **kwargs) -> dict: ...

       @abstractmethod
       async def generate_stream(self, prompt: str, **kwargs) -> AsyncIterator[str]: ...
   ```
2. Create provider implementations in `src/llm/providers/`:
   - `gemini.py` — Wraps Google Generative AI SDK
   - `openai.py` — Wraps OpenAI SDK
   - `anthropic.py` — Wraps Anthropic SDK
3. Create `src/llm/factory.py` with `get_llm()` function
4. Create `config/llm_routing.yaml`:
   ```yaml
   routing:
     planning: "gemini-2.0-flash"
     tool_select: "gemini-2.0-flash"
     code_gen: "claude-sonnet-4-6"
     evaluate: "gpt-4o"
     default: "gemini-2.0-flash"
   fallback: "gemini-2.0-flash"
   ```
5. Migrate each file one at a time:
   - Start with `planning.py` — replace `gemini_api_wrapper_json()` with `get_llm(LLMPurpose.PLANNING).generate_json()`
   - Then `web_browser.py` / `web_voyager.py`
   - Then `prompt_engine.py`
6. Remove the standalone LLM tool files (`tools/chatgpt.py`, `tools/anthropic.py`, `tools/gemini.py`) — these become provider implementations

**Validation:** Changing `config/llm_routing.yaml` to use a different model for planning works without code changes. All existing functionality preserved.

---

<a id="phase-3-parallel-execution"></a>
## Phase 3: Parallel Execution Engine

**Timeline:** Days 6-9
**Impact:** Performance (the single highest-impact improvement)
**Depends on:** Phase 0
**Research Context:** DynTaskMAS showed 21-33% execution time reduction, 35.4% improvement in resource utilization. LangGraph and CrewAI both support parallel node execution natively.

### Current State

`neuron_graph.py` has the graph infrastructure (queues, levels, in-degree tracking) but `execute_next_node()` processes **one node at a time** — strictly sequential BFS despite the DAG structure.

### Target State

Independent nodes at the same level execute concurrently via `asyncio.gather()`.

### Steps

1. **Add concurrency control to NeuronGraph:**
   ```python
   # In NeuronGraph.__init__()
   self.max_concurrency = max_concurrency or 6  # Configurable, default 6
   self.semaphore = asyncio.Semaphore(self.max_concurrency)
   ```

2. **Create `execute_ready_nodes()` method:**
   ```python
   async def execute_ready_nodes(self) -> list[dict]:
       """Execute all nodes with in_degree == 0 concurrently."""
       ready_nodes = [
           node_id for node_id, node in self.nodes.items()
           if node.in_degree == 0 and node.status == Status.PENDING
       ]

       if not ready_nodes:
           return []

       async def execute_with_semaphore(node_id: str):
           async with self.semaphore:
               return await self.execute_node(node_id)

       results = await asyncio.gather(
           *[execute_with_semaphore(nid) for nid in ready_nodes],
           return_exceptions=True  # Don't fail all if one fails
       )

       # Process results, update dependent nodes
       for node_id, result in zip(ready_nodes, results):
           if isinstance(result, Exception):
               await self.handle_node_failure(node_id, result)
           else:
               await self.mark_completed(node_id, result)
               await self._update_dependent_nodes(node_id)

       return results
   ```

3. **Replace the main execution loop:**
   ```python
   async def execute_graph(self):
       """Execute the entire graph with parallel independent nodes."""
       while self.has_pending_nodes():
           results = await self.execute_ready_nodes()
           if not results:
               # No progress — deadlock or all nodes failed
               break
           await self.send_graph_update()  # WebSocket visualization
       return self.collect_results()
   ```

4. **Add synchronization barriers for dependent nodes:**
   - After completing a node, decrement `in_degree` of all dependents
   - A dependent becomes ready only when its `in_degree` reaches 0
   - This is already partially implemented via `_update_dependent_nodes()` — fix the bug from Phase 0 and wire it into the new loop

5. **Add configurable execution strategies:**
   ```python
   class ExecutionStrategy(Enum):
       PARALLEL = "parallel"       # asyncio.gather on ready nodes
       SEQUENTIAL = "sequential"   # One at a time (current behavior)
       BREADTH_FIRST = "bfs"      # Level by level
   ```

6. **Update WebSocket visualization** to show parallel execution state — multiple nodes in `IN_PROGRESS` simultaneously

**Validation:**
- Create a test graph with 3 independent nodes. Verify they execute concurrently (wall-clock time ≈ max(node_times), not sum(node_times))
- Create a test graph with dependencies. Verify dependent nodes wait for prerequisites
- Verify no race conditions when updating shared graph state

---

<a id="phase-4-state-persistence"></a>
## Phase 4: State Persistence & Recovery

**Timeline:** Days 10-14
**Impact:** Reliability — crash recovery, long-running task support
**Depends on:** Phase 3
**Research Context:** LangGraph has built-in durable execution. Manus writes todo list to disk. OpenHands uses event sourcing. Replit's snapshot engine uses copy-on-write for instant recovery.

### Current State

All state is in-memory (`neuron_graph.py:28-40`):
```python
self.nodes: Dict[str, NeuronNode] = {}      # Lost on crash
self.node_edges: Dict[str, Set[str]] = {}   # Lost on crash
```

### Target State

Graph state checkpointed to MongoDB after each node completion. Resume-from-checkpoint on restart.

### Steps

1. **Define checkpoint schema:**
   ```python
   class GraphCheckpoint(BaseModel):
       checkpoint_id: str
       graph_id: str
       timestamp: datetime
       graph_state: dict          # Serialized NeuronGraph
       node_states: dict          # {node_id: {status, result, error}}
       node_edges: dict           # Adjacency list
       metadata: dict             # {total_nodes, completed, failed, elapsed_ms}
       parent_checkpoint_id: Optional[str]  # For branching
   ```

2. **Create `CheckpointStore` with MongoDB backend:**
   ```python
   class CheckpointStore:
       def __init__(self, mongo_uri: str, db_name: str = "visgen"):
           self.client = AsyncIOMotorClient(mongo_uri)
           self.db = self.client[db_name]
           self.checkpoints = self.db["checkpoints"]

       async def save(self, checkpoint: GraphCheckpoint) -> str: ...
       async def load(self, graph_id: str) -> Optional[GraphCheckpoint]: ...
       async def load_by_id(self, checkpoint_id: str) -> Optional[GraphCheckpoint]: ...
       async def list_checkpoints(self, graph_id: str) -> list[GraphCheckpoint]: ...
       async def delete_old(self, graph_id: str, keep_last: int = 5) -> int: ...
   ```

3. **Integrate checkpointing into execution loop:**
   ```python
   async def execute_graph(self):
       # Try to resume from checkpoint
       checkpoint = await self.checkpoint_store.load(self.graph_id)
       if checkpoint:
           self.restore_from_checkpoint(checkpoint)
           logger.info(f"Resumed graph {self.graph_id} from checkpoint {checkpoint.checkpoint_id}")

       while self.has_pending_nodes():
           results = await self.execute_ready_nodes()

           # Checkpoint after each batch of parallel nodes
           await self.checkpoint_store.save(self.create_checkpoint())

           await self.send_graph_update()

       return self.collect_results()
   ```

4. **Add serialization to NeuronNode:**
   ```python
   def to_dict(self) -> dict:
       return {
           "id": self.id,
           "task": self.task,
           "status": self.status.value,
           "result": self.result,
           "error": str(self.error) if self.error else None,
           "in_degree": self.in_degree,
           "level": self.level,
           "priority": self.priority.value,
           "created_at": self.created_at.isoformat(),
           "completed_at": self.completed_at.isoformat() if self.completed_at else None,
       }

   @classmethod
   def from_dict(cls, data: dict) -> "NeuronNode":
       ...
   ```

5. **Add checkpoint cleanup** — Keep last 5 checkpoints per graph, auto-delete older ones

6. **Fix MongoDB connection** — `database.py:11-14` uses sync `MongoClient` in async context. Replace with `motor.motor_asyncio.AsyncIOMotorClient`

**Validation:**
- Start a 5-node graph execution. Kill the process after 2 nodes complete. Restart. Verify it resumes from node 3.
- Verify checkpoint data in MongoDB contains complete graph state.
- Verify old checkpoints are cleaned up.

---

<a id="phase-5-error-handling"></a>
## Phase 5: Error Handling & Circuit Breakers

**Timeline:** Days 15-18
**Impact:** Reliability — the #1 production concern
**Depends on:** Phase 4
**Research Context:** Error cascading is the #1 reliability killer (Concentrix 2025). NIST mandates kill switches. Models sabotaged shutdown mechanisms in 79/100 tests — circuit breakers must be externally enforced.

### Current State

- `execution.py` — No try/except around `execute_task()` — one failure kills the entire graph
- `planning.py` — LLM call failures propagate immediately with no retry
- `neuron_graph.py` — Failure handler is commented out
- No circuit breakers, no budgets, no human escalation

### Steps

1. **Implement tiered error recovery on NeuronNode:**
   ```python
   class ErrorRecovery:
       MAX_RETRIES = 3
       BACKOFF_BASE = 2  # seconds

       @staticmethod
       async def execute_with_recovery(node: NeuronNode, execute_fn) -> Any:
           for attempt in range(ErrorRecovery.MAX_RETRIES):
               try:
                   return await asyncio.wait_for(
                       execute_fn(node),
                       timeout=node.timeout or 120  # seconds
                   )
               except asyncio.TimeoutError:
                   logger.warning(f"Node {node.id} timed out (attempt {attempt + 1})")
                   if attempt == ErrorRecovery.MAX_RETRIES - 1:
                       raise
               except TransientError as e:
                   wait = (ErrorRecovery.BACKOFF_BASE ** attempt) + random.uniform(0, 1)
                   logger.warning(f"Node {node.id} transient error, retrying in {wait:.1f}s: {e}")
                   await asyncio.sleep(wait)
               except PermanentError:
                   raise  # Don't retry permanent failures
           raise MaxRetriesExceeded(f"Node {node.id} failed after {ErrorRecovery.MAX_RETRIES} attempts")
   ```

2. **Classify errors:**
   ```python
   class TransientError(Exception):
       """Retry-able: rate limits, timeouts, temporary network issues."""

   class PermanentError(Exception):
       """Not retry-able: invalid input, auth failure, missing tool."""
   ```

3. **Implement circuit breakers:**
   ```python
   class CircuitBreaker:
       def __init__(self, failure_threshold: int = 5, reset_timeout: int = 60):
           self.failure_count = 0
           self.failure_threshold = failure_threshold
           self.reset_timeout = reset_timeout
           self.state = "closed"  # closed | open | half-open
           self.last_failure_time = None

       async def call(self, fn, *args, **kwargs):
           if self.state == "open":
               if time.time() - self.last_failure_time > self.reset_timeout:
                   self.state = "half-open"
               else:
                   raise CircuitOpenError("Circuit breaker is open")

           try:
               result = await fn(*args, **kwargs)
               self.on_success()
               return result
           except Exception as e:
               self.on_failure()
               raise
   ```

4. **Add resource budgets to NeuronGraph:**
   ```python
   class ExecutionBudget:
       max_total_tokens: int = 500_000
       max_wall_time_seconds: int = 600       # 10 minutes
       max_cost_dollars: float = 5.00
       max_retries_per_node: int = 3
       max_total_retries: int = 15

       # Tracking
       tokens_used: int = 0
       start_time: float = 0
       cost_accumulated: float = 0.0
       retries_used: int = 0

       def check(self) -> Optional[str]:
           """Returns reason string if budget exceeded, None if OK."""
           if self.tokens_used >= self.max_total_tokens:
               return f"Token budget exceeded: {self.tokens_used}/{self.max_total_tokens}"
           elapsed = time.time() - self.start_time
           if elapsed >= self.max_wall_time_seconds:
               return f"Time budget exceeded: {elapsed:.0f}s/{self.max_wall_time_seconds}s"
           if self.cost_accumulated >= self.max_cost_dollars:
               return f"Cost budget exceeded: ${self.cost_accumulated:.2f}/${self.max_cost_dollars:.2f}"
           return None
   ```

5. **Add loop detection:**
   ```python
   class LoopDetector:
       def __init__(self, window: int = 10):
           self.recent_actions: deque = deque(maxlen=window)

       def record(self, action: str):
           self.recent_actions.append(action)

       def is_looping(self) -> bool:
           if len(self.recent_actions) < 4:
               return False
           # Check for repeating patterns of length 1-3
           for pattern_len in range(1, 4):
               pattern = list(self.recent_actions)[-pattern_len:]
               if all(
                   list(self.recent_actions)[-(i+1)*pattern_len:-(i)*pattern_len or None] == pattern
                   for i in range(1, 3)
               ):
                   return True
           return False
   ```

6. **Integrate into execution loop:**
   ```python
   async def execute_graph(self):
       budget = ExecutionBudget(start_time=time.time())
       loop_detector = LoopDetector()

       while self.has_pending_nodes():
           budget_exceeded = budget.check()
           if budget_exceeded:
               logger.error(f"Budget exceeded: {budget_exceeded}")
               break

           if loop_detector.is_looping():
               logger.error("Loop detected — halting execution")
               break

           results = await self.execute_ready_nodes()
           for r in results:
               loop_detector.record(str(r))
               budget.tokens_used += r.get("tokens_used", 0)
               budget.cost_accumulated += r.get("cost", 0)

           await self.checkpoint_store.save(self.create_checkpoint())
   ```

**Validation:**
- Simulate a tool that fails transiently — verify 3 retries with exponential backoff, then failure
- Set a token budget of 1000 — verify execution halts when exceeded
- Create a graph with 3 identical nodes in sequence — verify loop detection triggers

---

<a id="phase-6-context-engineering"></a>
## Phase 6: Context Engineering & Working Memory

**Timeline:** Days 19-23
**Impact:** Reliability, cost — structured 500-token memory outperforms raw 200K-token history
**Depends on:** Phase 2 (LLM abstraction)
**Research Context:** Manus's context engineering achieves 93% context reduction. "Lost in the middle" causes <40% accuracy for mid-context information. JetBrains NeurIPS 2025 paper shows observation masking matches LLM summarization at lower cost.

### Steps

1. **Implement Manus-style todo rewriting:**
   ```python
   class WorkingMemory:
       def __init__(self):
           self.system_prompt: str = ""          # Stable prefix (KV-cache friendly)
           self.core_memory: dict = {}           # Self-editing blocks (MemGPT-style)
           self.current_plan: str = ""           # Rewritten after each step
           self.recent_context: list[dict] = []  # Last 2-3 turns in full
           self.compressed_context: str = ""     # Older turns summarized

       def build_prompt(self) -> list[dict]:
           """Build optimized prompt with stable prefix."""
           messages = [
               {"role": "system", "content": self.system_prompt},
               {"role": "system", "content": f"## Current Plan\n{self.current_plan}"},
               {"role": "system", "content": f"## Key Facts\n{self._format_core_memory()}"},
           ]
           if self.compressed_context:
               messages.append({"role": "system", "content": f"## Earlier Context (Summary)\n{self.compressed_context}"})
           messages.extend(self.recent_context)
           return messages

       async def update_plan(self, completed_step: str, result: str):
           """Rewrite the todo list after each step — keeps goals in recent attention."""
           self.current_plan = await self.llm.generate(
               f"Update this plan. Mark '{completed_step}' as done. "
               f"Result was: {result}\n\nCurrent plan:\n{self.current_plan}"
           )
   ```

2. **Implement context compression:**
   ```python
   async def compress_old_context(self):
       """When context exceeds threshold, summarize older turns."""
       if self.estimate_tokens() > self.max_context_tokens * 0.8:
           # Keep last 3 turns in full, summarize the rest
           old_turns = self.recent_context[:-3]
           self.compressed_context = await self.llm.generate(
               f"Summarize these conversation turns, preserving key decisions "
               f"and results:\n{self._format_turns(old_turns)}",
               purpose=LLMPurpose.SUMMARIZATION
           )
           self.recent_context = self.recent_context[-3:]
   ```

3. **Implement observation masking** (JetBrains approach — cheaper than LLM summarization):
   ```python
   def mask_observations(self, turn: dict) -> dict:
       """Replace verbose tool outputs with summaries, keeping action details."""
       if turn.get("role") == "tool":
           content = turn["content"]
           if len(content) > 500:
               # Keep first and last 100 chars, replace middle
               turn["content"] = f"{content[:100]}...[{len(content)} chars masked]...{content[-100:]}"
       return turn
   ```

4. **Ensure stable prompt prefixes for KV-cache optimization:**
   - System prompt must never change between calls
   - Tool definitions must be in stable order
   - Never inject timestamps into the system prompt prefix
   - Use append-only context — never rewrite earlier messages

**Validation:**
- Run a 20-step task. Verify context tokens stay under budget (not growing linearly).
- Verify the plan is rewritten after each step with accurate status.
- Verify KV-cache hit rate (if using a provider that reports it).

---

<a id="phase-7-memory-architecture"></a>
## Phase 7: Memory Architecture (5-Layer System)

**Timeline:** Days 24-38 (2 weeks)
**Impact:** Intelligence — enables learning from experience, persistent knowledge
**Depends on:** Phase 4 (persistence), Phase 6 (working memory)
**Research Context:** CoALA (Princeton) recommends 4 memory types. Synapse achieves +7.2 F1 with spreading activation. MemGPT's self-editing memory is foundational. Mem0's hybrid architecture delivers 26% accuracy improvement.

### Architecture

```
┌─────────────────────────────────────────────────────┐
│                 LAYER 1: WORKING MEMORY              │
│  Context window: system prompt + core blocks +       │
│  current plan + recent turns + compressed history    │
│  (Implemented in Phase 6)                            │
├─────────────────────────────────────────────────────┤
│                 LAYER 2: SHORT-TERM                   │
│  Session-level: full message history + summaries     │
│  Backend: Redis (hot) + File system (overflow)       │
├─────────────────────────────────────────────────────┤
│                 LAYER 3: EPISODIC                     │
│  Task execution traces with outcomes + strategies    │
│  Backend: PostgreSQL + pgvector                      │
│  Retrieval: similarity + recency + importance        │
├─────────────────────────────────────────────────────┤
│                 LAYER 4: SEMANTIC                     │
│  Knowledge graph: entities + relations + facts       │
│  Backend: Neo4j (graph) + pgvector (embeddings)      │
│  Retrieval: graph traversal + vector search + BM25   │
├─────────────────────────────────────────────────────┤
│                 LAYER 5: PROCEDURAL                   │
│  Skill library: verified code + success tracking     │
│  Backend: PostgreSQL + file system (code)            │
│  Retrieval: semantic similarity on descriptions      │
│  (Detailed in Phase 14)                              │
└─────────────────────────────────────────────────────┘
```

### Steps

#### 7.1 Short-Term Memory (Redis + File)
```python
class ShortTermMemory:
    def __init__(self, redis_client, workspace_dir: str):
        self.redis = redis_client
        self.workspace = Path(workspace_dir)

    async def store_message(self, session_id: str, message: dict):
        """Append message to session history."""
        await self.redis.rpush(f"session:{session_id}:messages", json.dumps(message))

    async def get_recent(self, session_id: str, n: int = 20) -> list[dict]:
        """Get last N messages."""
        raw = await self.redis.lrange(f"session:{session_id}:messages", -n, -1)
        return [json.loads(m) for m in raw]

    async def overflow_to_file(self, session_id: str):
        """Move old messages to file when Redis gets large."""
        ...
```

#### 7.2 Episodic Memory (PostgreSQL + pgvector)
```python
class EpisodicMemory:
    """Stores task execution experiences with hybrid retrieval."""

    async def store_episode(self, episode: Episode):
        """Store a completed task episode."""
        embedding = await self.embed(episode.summary)
        await self.db.execute("""
            INSERT INTO episodes (id, task, summary, outcome, steps,
                                  embedding, importance, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
        """, episode.id, episode.task, episode.summary, episode.outcome,
             json.dumps(episode.steps), embedding, episode.importance)

    async def recall(self, query: str, limit: int = 5) -> list[Episode]:
        """Hybrid retrieval: similarity + recency + importance."""
        query_embedding = await self.embed(query)
        return await self.db.fetch("""
            SELECT *,
                (0.5 * (1 - (embedding <=> $1))) +                    -- similarity
                (0.3 * (1.0 / (1 + EXTRACT(EPOCH FROM NOW() - created_at) / 86400))) +  -- recency decay
                (0.2 * importance)                                     -- importance
            AS score
            FROM episodes
            ORDER BY score DESC
            LIMIT $2
        """, query_embedding, limit)
```

#### 7.3 Semantic Memory (Knowledge Graph)

Start with RDFlib (already in requirements) and upgrade to Neo4j/Graphiti when scale demands it:

```python
class SemanticMemory:
    """Entity-relation knowledge store."""

    async def store_fact(self, subject: str, predicate: str, object: str,
                         source: str, confidence: float = 1.0):
        """Store a knowledge triple."""
        ...

    async def query(self, query: str) -> list[dict]:
        """Natural language → SPARQL/Cypher query → results."""
        ...

    async def extract_entities(self, text: str) -> list[Entity]:
        """Use LLM to extract entities and relations from text."""
        ...
```

#### 7.4 Memory Manager (Orchestrates all layers)
```python
class MemoryManager:
    """Unified interface to all memory layers."""

    def __init__(self, working: WorkingMemory, short_term: ShortTermMemory,
                 episodic: EpisodicMemory, semantic: SemanticMemory):
        self.working = working
        self.short_term = short_term
        self.episodic = episodic
        self.semantic = semantic

    async def recall(self, query: str, context: dict) -> MemoryRecall:
        """Search across all memory layers and return ranked results."""
        episodic_results = await self.episodic.recall(query)
        semantic_results = await self.semantic.query(query)
        recent_messages = await self.short_term.get_recent(context["session_id"])

        return MemoryRecall(
            episodic=episodic_results,
            semantic=semantic_results,
            recent=recent_messages,
        )

    async def learn(self, episode: Episode):
        """Store experience across appropriate memory layers."""
        await self.episodic.store_episode(episode)
        entities = await self.semantic.extract_entities(episode.summary)
        for entity in entities:
            await self.semantic.store_fact(entity.subject, entity.predicate, entity.object,
                                           source=episode.id)
```

**Validation:**
- Store 10 episodes. Query with a related task description. Verify top result is the most relevant episode.
- Store knowledge triples. Query with natural language. Verify correct facts returned.
- Run a task, complete it, verify episode is stored with full trace and outcome.

---

<a id="phase-8-human-in-the-loop"></a>
## Phase 8: Human-in-the-Loop

**Timeline:** Days 39-42
**Impact:** Trust, safety — every production framework has this
**Depends on:** Phase 4 (persistence for pause/resume), Phase 5 (error handling)
**Research Context:** LangGraph has built-in HITL. AutoGen has human oversight as core feature. OpenAI Agents SDK uses guardrails for approval gates.

### Steps

1. **Define action risk classification:**
   ```python
   class ActionRisk(Enum):
       SAFE = "safe"           # Read-only, reversible
       MODERATE = "moderate"   # Write within scope, logged
       RISKY = "risky"         # External side effects, needs approval
       FORBIDDEN = "forbidden" # Never allow

   RISK_CLASSIFICATION = {
       "file.read": ActionRisk.SAFE,
       "file.write": ActionRisk.MODERATE,
       "file.delete": ActionRisk.RISKY,
       "browser.navigate": ActionRisk.SAFE,
       "browser.fill_form": ActionRisk.MODERATE,
       "browser.submit": ActionRisk.RISKY,
       "email.send": ActionRisk.RISKY,
       "code.execute": ActionRisk.RISKY,
       "database.drop": ActionRisk.FORBIDDEN,
   }
   ```

2. **Implement approval gate:**
   ```python
   class ApprovalGate:
       async def request_approval(self, action: str, params: dict,
                                   risk: ActionRisk) -> bool:
           """Pause execution and request human approval."""
           request = ApprovalRequest(
               id=uuid4(),
               action=action,
               params=params,
               risk=risk,
               graph_id=self.current_graph_id,
               node_id=self.current_node_id,
               timestamp=datetime.utcnow(),
           )
           # Save checkpoint so we can resume
           await self.checkpoint_store.save(self.create_checkpoint())

           # Notify via WebSocket
           await self.ws.send({"type": "approval_request", "data": request.dict()})

           # Wait for response (with timeout)
           response = await asyncio.wait_for(
               self.approval_queue.get(),
               timeout=300  # 5 min timeout
           )
           return response.approved
   ```

3. **Add approval API endpoint:**
   ```python
   @app.post("/approve/{request_id}")
   async def approve_action(request_id: str, decision: ApprovalDecision):
       """Human approves or rejects a pending action."""
       ...
   ```

4. **Wire into ToolManager:**
   ```python
   async def execute_tool(self, tool_name: str, params: dict):
       risk = RISK_CLASSIFICATION.get(f"{tool_name}.{params.get('action')}", ActionRisk.MODERATE)

       if risk == ActionRisk.FORBIDDEN:
           raise ForbiddenAction(f"{tool_name} action is forbidden")

       if risk == ActionRisk.RISKY:
           approved = await self.approval_gate.request_approval(tool_name, params, risk)
           if not approved:
               return {"status": "rejected", "reason": "Human denied action"}

       return await self.tools[tool_name].execute(params)
   ```

**Validation:**
- Execute a graph with a `file.delete` action. Verify execution pauses and WebSocket notification is sent.
- Approve the action via API. Verify execution resumes.
- Reject the action. Verify the node handles rejection gracefully.

---

<a id="phase-9-guardrails"></a>
## Phase 9: Guardrails & Safety

**Timeline:** Days 43-47
**Impact:** Security — defense-in-depth against prompt injection and misuse
**Depends on:** Phase 8 (HITL)
**Research Context:** OWASP #1 risk for LLM apps is prompt injection. 77% of enterprises faced GenAI breaches (IBM 2025). OpenAI's tripwire pattern halts on policy violation.

### Steps

1. **Input guardrail** — Validate all user inputs and tool results before they enter LLM context:
   ```python
   class InputGuardrail:
       async def check(self, text: str) -> GuardrailResult:
           checks = await asyncio.gather(
               self.check_prompt_injection(text),
               self.check_pii(text),
               self.check_content_policy(text),
           )
           for result in checks:
               if result.blocked:
                   return result
           return GuardrailResult(passed=True)
   ```

2. **Output guardrail** — Validate LLM outputs before execution:
   ```python
   class OutputGuardrail:
       async def check(self, output: str, context: dict) -> GuardrailResult:
           # Check for hallucinated tool calls
           # Check for PII in responses
           # Check for policy violations
           ...
   ```

3. **Tool result guardrail** — Scan tool outputs before they re-enter the LLM context (prevents indirect prompt injection from web pages, database contents, etc.)

4. **Implement using Colang-style rules** (inspired by NeMo Guardrails):
   ```yaml
   # config/guardrails.yaml
   rules:
     - name: block_system_access
       condition: "tool == 'file' and path.startswith('/etc') or path.startswith('/sys')"
       action: block
       message: "Access to system directories is not allowed"

     - name: require_approval_for_email
       condition: "tool == 'email' and action == 'send'"
       action: require_approval

     - name: block_destructive_db
       condition: "tool == 'database' and action in ['drop', 'truncate', 'delete_all']"
       action: block
       message: "Destructive database operations are forbidden"
   ```

**Validation:**
- Send a prompt injection attempt. Verify it's blocked.
- Return a web page with embedded injection via browser tool. Verify tool result guardrail catches it.
- Attempt a forbidden tool action. Verify it's blocked with clear error message.

---

<a id="phase-10-sandboxing"></a>
## Phase 10: Tool Sandboxing & MCP Integration

**Timeline:** Days 48-58
**Impact:** Security (isolation), extensibility (standard tool protocol)
**Depends on:** Phase 9 (guardrails)
**Research Context:** Manus/E2B uses Firecracker microVMs (<200ms boot). OpenHands uses Docker. MCP has 97M monthly downloads and is the emerging standard.

### 10.1 Docker Sandboxing (Phase 1 of sandboxing)

**Steps:**
1. Create a Docker image for tool execution:
   ```dockerfile
   FROM python:3.11-slim
   RUN pip install playwright && playwright install chromium
   COPY tools/ /app/tools/
   WORKDIR /app
   USER nonroot  # Never run as root
   ```

2. Execute tools inside containers:
   ```python
   class SandboxedToolExecutor:
       async def execute(self, tool: str, params: dict, timeout: int = 120) -> dict:
           container = await self.docker.containers.run(
               image="visgen-tool-sandbox:latest",
               command=f"python -m tools.{tool} '{json.dumps(params)}'",
               mem_limit="512m",
               cpu_period=100000,
               cpu_quota=50000,  # 50% of one CPU
               network_mode="none",  # No network by default
               read_only=True,
               auto_remove=True,
               detach=True,
           )
           result = await asyncio.wait_for(container.wait(), timeout=timeout)
           return json.loads(await container.logs())
   ```

3. Allowlist network access per tool (browser needs network, file tool doesn't)

### 10.2 MCP Integration

**Steps:**
1. Create MCP server for VisGen tools:
   ```python
   # src/mcp/server.py
   from mcp.server import Server
   from mcp.types import Tool, TextContent

   server = Server("visgen-tools")

   @server.list_tools()
   async def list_tools() -> list[Tool]:
       return [
           Tool(name="file_read", description="Read a file", inputSchema={...}),
           Tool(name="browser_navigate", description="Navigate to URL", inputSchema={...}),
           # ... all tools
       ]

   @server.call_tool()
   async def call_tool(name: str, arguments: dict) -> list[TextContent]:
       result = await tool_manager.execute(name, arguments)
       return [TextContent(type="text", text=json.dumps(result))]
   ```

2. Create MCP client for consuming external MCP servers:
   ```python
   class MCPToolDiscovery:
       """Discover and load tools from external MCP servers."""
       async def discover(self, server_uri: str) -> list[Tool]:
           async with MCPClient(server_uri) as client:
               return await client.list_tools()

       async def call(self, server_uri: str, tool_name: str, args: dict) -> Any:
           async with MCPClient(server_uri) as client:
               return await client.call_tool(tool_name, args)
   ```

3. Add `search_tools` meta-tool for dynamic tool loading (prevents context bloat with many tools)

**Validation:**
- Execute a file read inside Docker sandbox. Verify it cannot access host filesystem outside workspace.
- Connect to an external MCP server. Verify tool discovery and execution works.
- Verify network-isolated tools cannot make outbound requests.

---

<a id="phase-11-observability"></a>
## Phase 11: Observability & Tracing

**Timeline:** Days 59-64
**Impact:** Debuggability, cost tracking, production readiness
**Depends on:** Phase 5 (error handling provides events to trace)
**Research Context:** OpenTelemetry GenAI semantic conventions are the industry standard. LangSmith for tracing, Arize Phoenix as open-source alternative.

### Steps

1. **Instrument with OpenTelemetry:**
   ```python
   from opentelemetry import trace
   from opentelemetry.sdk.trace import TracerProvider

   tracer = trace.get_tracer("visgen.brain")

   # In NeuronGraph execution
   async def execute_node(self, node_id: str):
       with tracer.start_as_current_span(
           f"node.execute",
           attributes={
               "node.id": node_id,
               "node.task": self.nodes[node_id].task,
               "node.level": self.nodes[node_id].level,
               "gen_ai.system": "visgen",
           }
       ) as span:
           result = await self._do_execute(node_id)
           span.set_attribute("node.status", result["status"])
           span.set_attribute("gen_ai.usage.input_tokens", result.get("input_tokens", 0))
           span.set_attribute("gen_ai.usage.output_tokens", result.get("output_tokens", 0))
           return result
   ```

2. **Add LLM call tracing:**
   ```python
   # In BaseLLM.generate()
   async def generate(self, prompt: str, **kwargs) -> str:
       with tracer.start_as_current_span(
           f"llm.generate",
           attributes={
               "gen_ai.request.model": self.model,
               "gen_ai.operation.name": "generate",
           }
       ) as span:
           result = await self._call_provider(prompt, **kwargs)
           span.set_attribute("gen_ai.response.model", result.model)
           span.set_attribute("gen_ai.usage.input_tokens", result.input_tokens)
           span.set_attribute("gen_ai.usage.output_tokens", result.output_tokens)
           return result.text
   ```

3. **Add cost tracking:**
   ```python
   COST_PER_TOKEN = {
       "gemini-2.0-flash": {"input": 0.075 / 1_000_000, "output": 0.30 / 1_000_000},
       "gpt-4o": {"input": 2.50 / 1_000_000, "output": 10.0 / 1_000_000},
       "claude-sonnet-4-6": {"input": 3.0 / 1_000_000, "output": 15.0 / 1_000_000},
   }
   ```

4. **Create dashboard endpoint** returning per-task metrics:
   ```json
   {
     "task_id": "...",
     "total_tokens": 45230,
     "total_cost_usd": 0.034,
     "wall_time_seconds": 23.4,
     "nodes_executed": 7,
     "nodes_failed": 1,
     "retries": 2,
     "tools_called": ["browser.navigate", "file.write", "code.execute"]
   }
   ```

**Validation:**
- Execute a multi-node graph. Verify traces appear in configured backend (Jaeger, console, or file).
- Verify token counts and costs are accurate per LLM call.
- Verify end-to-end trace connects API request → graph execution → node → LLM call → tool call.

---

<a id="phase-12-testing"></a>
## Phase 12: Testing Infrastructure

**Timeline:** Days 65-74
**Impact:** Quality, regression prevention — currently 0% test coverage
**Depends on:** Phase 2 (LLM abstraction for mocking), Phase 3 (execution engine)
**Research Context:** OpenHands refactored specifically for testability. Anthropic's eval framework: start with 20-50 simple tasks drawn from real failures. Industry standard: 80%+ coverage.

### Steps

1. **Set up test infrastructure:**
   ```bash
   pip install pytest pytest-asyncio pytest-cov pytest-mock httpx
   ```
   ```toml
   # pyproject.toml
   [tool.pytest.ini_options]
   asyncio_mode = "auto"
   testpaths = ["tests"]
   ```

2. **Decouple NeuronGraph from WebSocket** (currently requires live WS server):
   ```python
   class NeuronGraph:
       def __init__(self, ws_server=None, checkpoint_store=None):
           self.ws = ws_server or NullWebSocket()  # No-op if no WS
           self.checkpoint_store = checkpoint_store or InMemoryCheckpointStore()
   ```

3. **Create mock LLM for testing:**
   ```python
   class MockLLM(BaseLLM):
       def __init__(self, responses: list[str]):
           self.responses = iter(responses)

       async def generate(self, prompt: str, **kwargs) -> str:
           return next(self.responses)

       async def generate_json(self, prompt: str, schema: dict, **kwargs) -> dict:
           return json.loads(next(self.responses))
   ```

4. **Write unit tests for core components:**
   - `tests/unit/test_neuron_graph.py` — Graph construction, execution order, parallel execution, failure handling
   - `tests/unit/test_data_models.py` — Pydantic model validation
   - `tests/unit/test_circuit_breaker.py` — State transitions, threshold behavior
   - `tests/unit/test_memory.py` — Store/recall across memory layers
   - `tests/unit/test_guardrails.py` — Input/output validation

5. **Write integration tests:**
   - `tests/integration/test_execution_flow.py` — End-to-end: API request → planning → graph execution → result
   - `tests/integration/test_tool_execution.py` — Real tool calls in Docker sandbox
   - `tests/integration/test_persistence.py` — Checkpoint save/restore cycle

6. **Write agent evals** (Anthropic's framework):
   - `tests/evals/` — 20-50 task definitions with expected outcomes
   - Grade outcomes, not paths
   - Track success rate, cost per task, steps to completion

7. **Add CI pipeline** (GitHub Actions):
   ```yaml
   # .github/workflows/test.yml
   - run: pytest tests/unit/ --cov=src --cov-report=term-missing
   - run: pytest tests/integration/ -m "not slow"
   ```

**Validation:** `pytest --cov` shows >60% coverage on core modules. CI passes on every push.

---

<a id="phase-13-multi-agent"></a>
## Phase 13: Multi-Agent Foundation

**Timeline:** Days 75-90
**Impact:** Enables agent specialization and parallel task solving
**Depends on:** Phase 3 (parallel execution), Phase 7 (memory), Phase 10 (MCP)
**Research Context:** A2A protocol for inter-agent communication. Hierarchical orchestrator-worker is most battle-tested. MetaGPT's structured communication reduces errors by 30-50%.

### Steps

1. **Define agent roles:**
   ```python
   class AgentRole(Enum):
       PLANNER = "planner"         # Decomposes tasks into graphs
       RESEARCHER = "researcher"   # Information gathering
       CODER = "coder"             # Code generation and execution
       BROWSER = "browser"         # Web automation
       REVIEWER = "reviewer"       # Quality checking
       ORCHESTRATOR = "orchestrator"  # Coordinates other agents
   ```

2. **Create agent registry:**
   ```python
   class AgentRegistry:
       """Discovers and manages available agents."""
       agents: dict[str, AgentConfig]

       def find_best_agent(self, task_description: str) -> AgentConfig:
           """Match task to most suitable agent based on role and skills."""
           ...
   ```

3. **Implement orchestrator-worker pattern:**
   ```python
   class OrchestratorAgent:
       async def execute(self, task: str):
           # 1. Decompose task
           plan = await self.planner.decompose(task)

           # 2. Assign subtasks to specialist agents
           assignments = self.assign_agents(plan)

           # 3. Execute (parallel where possible)
           results = await asyncio.gather(*[
               agent.execute(subtask)
               for agent, subtask in assignments
           ])

           # 4. Synthesize results
           return await self.synthesize(results)
   ```

4. **Implement structured message passing** (not free-form chat):
   ```python
   class AgentMessage(BaseModel):
       from_agent: str
       to_agent: str
       message_type: str  # "task", "result", "question", "feedback"
       content: dict      # Structured payload
       metadata: dict     # Trace ID, timestamp, etc.
   ```

5. **Add shared blackboard for multi-agent collaboration:**
   ```python
   class Blackboard:
       """Shared knowledge base for agent coordination."""
       async def post(self, key: str, value: Any, agent_id: str): ...
       async def read(self, key: str) -> Any: ...
       async def subscribe(self, pattern: str, callback): ...
   ```

**Validation:**
- Create an orchestrator with 2 worker agents. Assign a task requiring both. Verify parallel execution and result synthesis.
- Verify structured messages are used (not free-form text between agents).
- Verify shared blackboard correctly propagates information.

---

<a id="phase-14-skill-library"></a>
## Phase 14: Skill Library & Procedural Memory

**Timeline:** Days 91-100
**Impact:** Intelligence — learn from experience, avoid repeating work
**Depends on:** Phase 7 (memory architecture)
**Research Context:** VOYAGER's skill library enables compositional learning. MACLA compresses 2,851 trajectories into 187 procedures. Bayesian success tracking enables confidence-based skill selection.

### Steps

1. **Define skill schema:**
   ```python
   class Skill(BaseModel):
       id: str
       name: str
       description: str           # Used for semantic retrieval
       code: str                  # Executable Python code
       embedding: list[float]     # Description embedding
       prerequisites: list[str]   # Skills this depends on
       success_count: int = 0
       failure_count: int = 0

       @property
       def success_rate(self) -> float:
           total = self.success_count + self.failure_count
           if total == 0:
               return 0.5  # Prior
           return self.success_count / total
   ```

2. **Create skill library with CRUD + retrieval:**
   ```python
   class SkillLibrary:
       async def add_skill(self, skill: Skill): ...
       async def find_skills(self, task: str, top_k: int = 5) -> list[Skill]: ...
       async def update_success(self, skill_id: str, success: bool): ...
       async def compose(self, skill_ids: list[str]) -> str:
           """Compose multiple skills into a single executable."""
           ...
   ```

3. **Auto-extract skills from successful task executions:**
   ```python
   async def extract_skill(self, episode: Episode) -> Optional[Skill]:
       """After a successful task, ask LLM if this is a reusable skill."""
       response = await self.llm.generate_json(
           f"Analyze this task execution. If it contains a reusable pattern, "
           f"extract it as a named skill with description and code.\n"
           f"Task: {episode.task}\nSteps: {episode.steps}\nResult: {episode.outcome}",
           schema=SkillExtractionSchema
       )
       if response["is_reusable"]:
           return Skill(name=response["name"], description=response["description"],
                       code=response["code"])
       return None
   ```

4. **Integrate into planning** — before generating a new plan, check if existing skills can solve subtasks

**Validation:**
- Execute a novel task successfully. Verify a skill is extracted.
- Execute a similar task. Verify the extracted skill is found and reused.
- Verify Bayesian success tracking updates after each use.

---

<a id="phase-15-benchmarking"></a>
## Phase 15: Benchmarking & Evaluation

**Timeline:** Days 101-110
**Impact:** Measurement — know where you stand against SOTA
**Depends on:** Phase 12 (testing infrastructure)
**Research Context:** GAIA for general capability, WebArena for web tasks. Track cost-adjusted success rate as the primary production metric.

### Steps

1. **Set up GAIA benchmark:**
   ```bash
   pip install inspect-evals
   # Request dataset access on HuggingFace
   ```

2. **Set up WebArena:**
   ```bash
   pip install browsergym-webarena
   # Deploy Docker environments for test sites
   ```

3. **Define internal eval suite** (20-50 tasks):
   ```yaml
   # evals/tasks.yaml
   - id: "file_crud_01"
     description: "Create a file, write content, read it back, verify, delete"
     expected_outcome: "File content matches written content"
     max_cost: 0.05
     max_steps: 10

   - id: "web_search_01"
     description: "Find the current weather in San Francisco"
     expected_outcome: "Returns temperature and conditions"
     max_cost: 0.10
     max_steps: 15

   - id: "multi_step_01"
     description: "Research a topic, write a summary, save to file"
     expected_outcome: "File exists with coherent summary"
     max_cost: 0.50
     max_steps: 30
   ```

4. **Track metrics dashboard:**
   - Task success rate (overall and per-category)
   - Cost per task (tokens + dollars)
   - Steps to completion
   - Retry rate
   - Cost-adjusted success rate: `success_rate / avg_cost_per_task`

**Validation:**
- Run internal eval suite. Establish baseline success rate.
- Run GAIA Level 1. Record score.
- Set improvement targets for each subsequent release.

---

<a id="appendix-a"></a>
## Appendix A: Architecture Reference

### Target Architecture (v2)

```
┌─────────────────────────────────────────────────────────────────┐
│                        API LAYER                                 │
│  FastAPI + JWT Auth + Rate Limiting + Input Guardrails           │
├─────────────────────────────────────────────────────────────────┤
│                     ORCHESTRATION LAYER                          │
│  Orchestrator Agent → Agent Registry → Agent Router              │
│  Message Bus (RabbitMQ) ← Structured Messages                   │
├─────────────────────────────────────────────────────────────────┤
│                     COGNITIVE LAYER                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐           │
│  │Perception│ │Reasoning │ │Planning  │ │Learning  │           │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘           │
│                                                                  │
│  ┌──────────────────────────────────────────────────┐           │
│  │           MEMORY MANAGER (5-Layer)                │           │
│  │  Working → Short-Term → Episodic → Semantic →     │           │
│  │  Procedural (Skill Library)                       │           │
│  └──────────────────────────────────────────────────┘           │
├─────────────────────────────────────────────────────────────────┤
│                   EXECUTION ENGINE                               │
│  NeuronGraph (DAG) → Parallel Executor → Circuit Breakers       │
│  Checkpointing → Error Recovery → Budget Enforcement            │
│  HITL Approval Gates                                             │
├─────────────────────────────────────────────────────────────────┤
│                      TOOL LAYER                                  │
│  MCP Server ← ToolManager → Docker Sandbox                      │
│  Browser │ File │ Code │ Database │ Email │ Desktop │ Search    │
│  Output Guardrails → Input Guardrails (on tool results)         │
├─────────────────────────────────────────────────────────────────┤
│                   LLM ABSTRACTION                                │
│  get_llm(purpose) → Provider Adapters → Model Routing           │
│  Prompt Caching │ Token Tracking │ Cost Optimization            │
├─────────────────────────────────────────────────────────────────┤
│                   INFRASTRUCTURE                                 │
│  MongoDB (state) │ PostgreSQL+pgvector (memory) │ Redis (cache) │
│  OpenTelemetry (traces) │ WebSocket (visualization)             │
│  Docker (sandboxing) │ RabbitMQ (message bus)                   │
└─────────────────────────────────────────────────────────────────┘
```

---

<a id="appendix-b"></a>
## Appendix B: Technology Decisions

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **State persistence** | MongoDB | Already in stack, document-flexible, good for graph state |
| **Episodic memory** | PostgreSQL + pgvector | Hybrid retrieval (SQL + vector), eliminates separate vector DB |
| **Knowledge graph** | RDFlib → Neo4j | Start with existing dep, upgrade when scale demands |
| **Cache / hot memory** | Redis | Industry standard, pub/sub for events |
| **LLM abstraction** | Custom factory | Simpler than LangChain's abstractions, full control |
| **Tool protocol** | MCP | 97M monthly downloads, industry standard |
| **Sandboxing** | Docker → Firecracker | Docker for MVP, Firecracker for production |
| **Tracing** | OpenTelemetry | Vendor-neutral, GenAI semantic conventions |
| **Message bus** | RabbitMQ | Already in stack, reliable |
| **Testing** | pytest + pytest-asyncio | Python standard, async support |

---

<a id="appendix-c"></a>
## Appendix C: Key Paper References

| Paper | Relevance | Phase |
|-------|-----------|-------|
| CoALA (arXiv:2309.02427) | Memory architecture blueprint | 7 |
| LATS (arXiv:2310.04406) | Tree search for planning | Future |
| DynTaskMAS (arXiv:2503.07675) | Parallel DAG execution | 3 |
| MemGPT (arXiv:2310.08560) | Self-editing working memory | 6, 7 |
| Reflexion (arXiv:2303.11366) | Self-critique after failures | 14 |
| Synapse (arXiv:2601.02744) | Spreading activation for retrieval | 7 |
| VOYAGER | Skill library design | 14 |
| MACLA (AAMAS 2026) | Procedure compression + Bayesian tracking | 14 |
| Manus Context Engineering | KV-cache optimization, context design | 6 |
| OpenHands (arXiv:2407.16741) | Production agent engineering | 10, 12 |
| RouteLLM (COLM 2025) | Model routing for cost optimization | 2 |
| ReAcTree | Hierarchical task trees | 3 |
| GraphRAG | Community detection for knowledge graphs | 7 |
| Graphiti/Zep | Temporal knowledge graph | 7 |

---

## Execution Timeline Summary

| Phase | Days | Focus | Key Deliverable |
|-------|------|-------|-----------------|
| **0** | 1 | Security & bugs | Application runs safely |
| **1** | 2-3 | Code hygiene | Clean, navigable codebase |
| **2** | 4-5 | LLM abstraction | `get_llm(purpose)` factory |
| **3** | 6-9 | Parallel execution | asyncio.gather on DAG |
| **4** | 10-14 | State persistence | MongoDB checkpointing |
| **5** | 15-18 | Error handling | Circuit breakers + budgets |
| **6** | 19-23 | Context engineering | Working memory + compression |
| **7** | 24-38 | Memory architecture | 5-layer memory system |
| **8** | 39-42 | Human-in-the-loop | Approval gates |
| **9** | 43-47 | Guardrails | Input/output/tool validation |
| **10** | 48-58 | Sandboxing + MCP | Docker isolation + MCP server |
| **11** | 59-64 | Observability | OpenTelemetry tracing + costs |
| **12** | 65-74 | Testing | 60%+ coverage, CI pipeline |
| **13** | 75-90 | Multi-agent | Orchestrator-worker pattern |
| **14** | 91-100 | Skill library | Procedural memory + learning |
| **15** | 101-110 | Benchmarking | GAIA + WebArena baselines |

**Total: ~110 working days (~5 months)**

---

*This MDI synthesizes findings from [RESEARCH.md](RESEARCH.md), [ANALYSIS.md](ANALYSIS.md), [MEMORY_SYSTEMS_RESEARCH.md](MEMORY_SYSTEMS_RESEARCH.md), [ARCHITECTURE.md](ARCHITECTURE.md), and [ROADMAP.md](ROADMAP.md). Every recommendation is backed by SOTA research and validated against production frameworks.*
