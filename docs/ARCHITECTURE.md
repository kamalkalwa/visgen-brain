# Technical Architecture

## System Overview

VisGen AI Brain is a layered system with four primary tiers:

```
┌─────────────────────────────────────────────────────────────┐
│                      API Layer                              │
│  FastAPI Gateway  ·  JWT Auth  ·  WebSocket Server          │
├─────────────────────────────────────────────────────────────┤
│                 Orchestration Layer                          │
│  ModuleOrchestrator  ·  RabbitMQ Message Bus                │
├─────────────────────────────────────────────────────────────┤
│                  Cognitive Layer                             │
│  Perception · Reasoning · Planning · Memory · Knowledge     │
│  Learning · NeuronGraph Engine                              │
├─────────────────────────────────────────────────────────────┤
│                   Tool Layer                                │
│  ToolManager · WebBrowser · Desktop · File · Code           │
│  Database · Email · LLM Adapters (Gemini/OpenAI/Claude)     │
├─────────────────────────────────────────────────────────────┤
│               Infrastructure Layer                          │
│  RabbitMQ · MongoDB · ChromaDB · Docker · RDFlib            │
└─────────────────────────────────────────────────────────────┘
```

---

## 1. API Layer

### Files
- `main.py` — Application entry point, initializes environment, starts FastAPI/uvicorn
- `api_gateway.py` — REST API definitions

### Endpoints

| Endpoint | Auth | Purpose |
|----------|------|---------|
| `POST /token` | No | JWT authentication (username/password → access token) |
| `POST /chat` | JWT | Process a natural language message |
| `POST /task` | JWT | Submit a task for autonomous planning + execution |
| `GET /status` | JWT | Query module health and status |

### Authentication Flow
```
Client → POST /token (credentials) → JWT token
Client → POST /chat (token + message) → Response
```

JWT tokens are signed with `HS256` and expire after 30 minutes. The secret key is loaded from the `JWT_SECRET_KEY` environment variable.

---

## 2. Orchestration Layer

### Module Orchestrator (`integration/module_orchestrator.py`)

The central nervous system of the architecture. It:

1. Initializes all cognitive modules
2. Routes `InterModuleMessage` objects between modules via RabbitMQ queues
3. Tracks module health and status
4. Handles message acknowledgement and error routing

### Message Bus

Communication uses **RabbitMQ** (via `aio-pika`). Each module has a dedicated queue. Messages are typed using `MessageType`:

```python
class MessageType(Enum):
    TASK = "task"
    DATA = "data"
    QUERY = "query"
    RESPONSE = "response"
    EVENT = "event"
```

### InterModuleMessage (`integration/data_models.py`)

The universal message format between all modules:

```python
class InterModuleMessage(BaseModel):
    id: str                              # UUID
    type: str                            # MessageType value
    description: str                     # Human-readable description
    status: Status                       # PENDING/IN_PROGRESS/COMPLETED/FAILED
    priority: Priority                   # LOW/MEDIUM/HIGH/CRITICAL
    source: str                          # Originating module
    destination: str                     # Target module
    data: Dict[str, Any]                 # Payload
    parameters: Dict[str, Any]           # Execution parameters
    context: Dict[str, Any]              # Contextual information
    actions: List[Dict[str, Any]]        # Actions to execute
    dependencies: Set[str]               # Task IDs this depends on
    tool: str                            # Tool to use for execution
    # ... additional fields for timing, assignment, I/O data
```

---

## 3. Cognitive Layer

### 3.1 Perception (`integration/perception.py`)

Classifies incoming input by modality (visual, auditory, textual) and extracts structured features:

- **Visual**: OpenCV image processing, OCR via Pytesseract
- **Auditory**: Audio feature extraction
- **Textual**: NLP processing via Transformers, sentiment analysis

### 3.2 Reasoning (`integration/reasoning.py`)

Applies logical analysis to data and decisions. Uses LLM calls for complex reasoning chains and decision evaluation.

### 3.3 Planning (`integration/planning.py`)

The planning module converts a high-level task description into a `PlanGraph`:

```
User Task → LLM (Gemini) → List[AtomicTask] → PlanGraph (DAG)
```

Each `AtomicTask` includes:
- Description of what to do
- Estimated duration
- Required tool
- Ordered list of actions
- Dependency task IDs

The LLM prompt (`integration/prompt_engine.py`) instructs the model to produce a JSON plan with explicit dependencies and tool assignments.

### 3.4 Memory (`integration/memory.py`)

Manages short-term and long-term memory stores:
- **Short-term**: In-memory context for the current task session
- **Long-term**: Persisted to MongoDB/ChromaDB for cross-session retrieval
- **Vector search**: Sentence Transformers embeddings for semantic memory lookup

### 3.5 Knowledge (`integration/knowledge.py`)

Maintains an RDF knowledge graph using `rdflib`:
- Stores facts as subject-predicate-object triples
- Supports SPARQL queries for structured knowledge retrieval
- Inference of new knowledge from existing triples

### 3.6 Learning (`integration/learning.py`)

Updates ML models based on task execution outcomes:
- Decision tree classifiers for tool selection
- Neural network models for priority prediction
- Experience replay from historical task data

---

## 4. NeuronGraph Engine

**The core execution engine.** File: `integration/neuron_graph.py`

### Components

#### NeuronGraph
Manages the full DAG of tasks:

```python
class NeuronGraph:
    nodes: Dict[str, NeuronNode]        # All task nodes
    node_edges: Dict[str, Set[str]]     # Dependency edges
    node_queues: defaultdict(list)       # Priority queues per level
    node_in_degree: defaultdict(int)     # Dependency count per node
    node_levels: defaultdict(int)        # Topological level per node
```

Key operations:
- `add_node()` — Register a task node
- `add_dependency()` — Create an edge (with cycle detection)
- `execute_next_node()` — Pop highest-priority ready node and run it
- `handle_completed_task()` — Decrement in-degree of dependents, enqueue newly ready nodes
- `send_graph_update()` — Push state to WebSocket clients

#### NeuronNode
Wraps an `AtomicTask` with execution logic:

```python
class NeuronNode:
    task: AtomicTask
    state: NeuronNodeState  # PENDING → IN_PROGRESS → COMPLETED | FAILED
    valid_transitions: Dict[State, List[State]]
```

Key behaviors:
- **Self-decomposition**: Calls LLM to create subtasks, adds them to the parent graph
- **Action execution**: Runs each action via `ToolManager`
- **Failure handling**: LLM-driven decision to retry, delete, or re-decompose
- **Retry logic**: Exponential backoff via `tenacity` (3 attempts)

#### NeuronAgent
Top-level orchestrator that:
1. Starts the WebSocket server for graph visualization
2. Starts an HTTP server for the visualizer UI
3. Creates the root NeuronNode from user input
4. Triggers graph execution

### Execution Flow

```
1. User submits task
2. Root NeuronNode created from task
3. Node.run() called:
   a. State → IN_PROGRESS
   b. create_subtasks() → LLM generates child tasks
   c. Child NeuronNodes added to graph with dependencies
   d. run_task() → Execute own actions via ToolManager
   e. State → COMPLETED (or FAILED → handle_failure)
4. Graph decrements in-degree of dependent nodes
5. Newly ready nodes execute (repeat from step 3)
6. Continue until all nodes COMPLETED or graph stuck
```

### Cycle Detection

Before adding any dependency edge, the graph runs DFS-based cycle detection. If adding the edge would create a cycle, a `RecursionError` is raised and the edge is rejected.

### Visualization

State changes are broadcast via WebSocket (`integration/websocket_server.py`) to a browser-based graph visualizer (`templates/graph_visualizer.html`).

---

## 5. Tool Layer

### ToolManager (`tools/tool_manager.py`)

Central registry for all tools. Responsibilities:
- Register and discover available tools
- Transform high-level actions into tool-specific calls using LLM
- Execute actions and return results

### Available Tools

| Tool | File | Capabilities |
|------|------|-------------|
| **WebBrowser** | `tools/web_browser.py` | Navigate URLs, click elements, extract text, fill forms (Playwright + LangGraph) |
| **Desktop** | `tools/desktop.py` | Mouse/keyboard control, screen capture, app interaction (PyAutoGUI) |
| **File** | `tools/file.py` | Read, write, search, organize files |
| **CodeExecutor** | `tools/code_executor.py` | Run Python/shell code in sandboxed environments |
| **ChatGPT** | `tools/chatgpt.py` | Call OpenAI GPT models |
| **Gemini** | `tools/gemini.py` | Call Google Gemini models |
| **Anthropic** | `tools/anthropic.py` | Call Anthropic Claude models |
| **Database** | `tools/database.py` | MongoDB/SQL database operations |
| **Email** | `tools/email.py` | Send and read emails |
| **SocialMedia** | `tools/social_media.py` | Social media API interactions |
| **DataAnalysis** | `tools/data_analysis.py` | Data processing and visualization |
| **Voice** | `tools/voice.py` | Text-to-speech, speech-to-text |
| **Web** | `tools/web.py` | Web search (DuckDuckGo), web scraping |

### Tool Interface

All tools extend `BaseTool` (`tools/base.py`) and implement:
```python
class BaseTool:
    name: str
    description: str
    async def execute(self, action: Dict[str, Any]) -> Any
```

### Web Browser Agent

The most sophisticated tool. Built with **LangGraph** for stateful multi-step browser interactions:

1. **Annotate** — Inject JavaScript to label interactive elements on the page
2. **Reason** — LLM (Gemini) decides which element to interact with
3. **Act** — Execute the chosen browser action (click, type, scroll, navigate)
4. **Loop** — Repeat until the subtask objective is achieved

---

## 6. Work Environment

### Files: `work_environment/`

A simulation layer that models organizational constructs:

| Entity | File | Purpose |
|--------|------|---------|
| Environment | `environment.py` | Container for all entities, runs simulation |
| Agent | `agent.py` | Individual worker with skills and capacity |
| Task | `task.py` | Work item with status, priority, dependencies |
| Project | `project.py` | Collection of related tasks |
| Workflow | `workflow.py` | Ordered sequence of steps |
| Goal | `goal.py` | High-level objective tracking |
| Organization | `organization.py` | Team structure and hierarchy |
| Meeting | `meeting.py` | Scheduled coordination events |
| Resource | `resource.py` | Shared resource management |
| Skill | `skill.py` | Capability definitions |

---

## 7. Data Flow Diagram

```
┌──────────┐    HTTP     ┌──────────────┐    RabbitMQ    ┌──────────────┐
│  Client   │ ────────── │  API Gateway  │ ────────────── │ Orchestrator │
└──────────┘             └──────────────┘                └──────┬───────┘
                                                                │
                         ┌──────────────────────────────────────┤
                         │              │              │        │
                    ┌────▼────┐   ┌─────▼─────┐  ┌────▼────┐  ...
                    │Planning │   │ Reasoning │  │ Memory  │
                    └────┬────┘   └───────────┘  └─────────┘
                         │
                    ┌────▼────────────┐
                    │   NeuronGraph   │
                    │   ┌─────┐       │    WebSocket    ┌────────────┐
                    │   │Node1│──┐    │ ──────────────── │ Visualizer │
                    │   └─────┘  │    │                 └────────────┘
                    │   ┌─────┐  │    │
                    │   │Node2│◄─┘    │
                    │   └──┬──┘       │
                    │   ┌──▼──┐       │
                    │   │Node3│       │
                    │   └─────┘       │
                    └────┬────────────┘
                         │
                    ┌────▼────────────┐
                    │  Tool Manager   │
                    │  ┌───────────┐  │
                    │  │ Browser   │  │
                    │  │ Desktop   │  │
                    │  │ File I/O  │  │
                    │  │ LLMs      │  │
                    │  └───────────┘  │
                    └─────────────────┘
```

---

## 8. Technology Stack

### Runtime
| Technology | Version | Purpose |
|-----------|---------|---------|
| Python | 3.10+ | Primary language |
| FastAPI | >=0.95.2 | HTTP API framework |
| uvicorn | >=0.15.0 | ASGI server |
| asyncio | stdlib | Async I/O |

### LLM Integration
| Technology | Version | Purpose |
|-----------|---------|---------|
| LangChain | 0.2.15 | LLM orchestration |
| LangGraph | 0.1.1 | Stateful agent graphs |
| langchain-google-genai | 1.0.7 | Gemini integration |
| langchain-openai | 0.1.15 | OpenAI integration |
| langchain-anthropic | 0.1.19 | Claude integration |
| google-generativeai | latest | Direct Gemini API |

### Data & Knowledge
| Technology | Version | Purpose |
|-----------|---------|---------|
| RDFlib | 7.0.0 | Knowledge graph (RDF triples) |
| ChromaDB | via langchain-chroma | Vector embeddings store |
| MongoDB | via pymongo | Document persistence |
| Sentence Transformers | 3.0.1 | Text embeddings |

### Automation
| Technology | Version | Purpose |
|-----------|---------|---------|
| Playwright | 1.42.0 | Browser automation |
| Selenium | latest | Alternative browser automation |
| PyAutoGUI | latest | Desktop GUI automation |
| OpenCV | latest | Image processing |
| Pytesseract | 0.3.0 | OCR |

### Infrastructure
| Technology | Version | Purpose |
|-----------|---------|---------|
| RabbitMQ | via aio-pika 6.8.0 | Inter-module messaging |
| Docker | 7.1.0 | Container management |
| Paramiko | 3.4.0 | SSH remote execution |
| PyJWT | >=2.3.0 | JWT authentication |

---

## 9. Configuration

### Environment Variables

| Variable | Purpose |
|----------|---------|
| `JWT_SECRET_KEY` | Secret for JWT token signing |
| `GOOGLE_API_KEY` | Google Gemini API key |
| `OPENAI_API_KEY` | OpenAI API key |
| `ANTHROPIC_API_KEY` | Anthropic Claude API key |
| `RABBITMQ_URL` | RabbitMQ connection string |
| `MONGODB_URL` | MongoDB connection string |

### Logging

Centralized logging via `utils/logger.py`. All modules use the shared logger with configurable levels (DEBUG, INFO, WARNING, ERROR, CRITICAL).
