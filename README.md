# VisGen AI Brain

An autonomous AI agent framework that mimics **cognitive brain architecture** to decompose, plan, execute, and learn from complex multi-step tasks.

Give it a high-level task like *"Research AI safety trends and summarize findings"* — and it will perceive the request, reason about it, decompose it into a dependency graph of subtasks, execute them with integrated tools, and learn from the outcomes.

---

## Architecture

```mermaid
graph TB
    User([User / Client])
    User -->|REST / WebSocket| API[FastAPI Gateway :8000]

    API --> Orch[Module Orchestrator]
    Orch -->|RabbitMQ| Bus[(Message Bus)]

    subgraph Cognitive Modules
        Perc[Perception]
        Reas[Reasoning]
        Plan[Planning]
        Mem[Memory]
        Know[Knowledge]
        Learn[Learning]
    end

    Bus --> Perc & Reas & Plan & Mem & Know & Learn

    Plan -->|produces| NG[NeuronGraph Engine]

    subgraph NeuronGraph
        NG -->|DAG of| N1[Task Node A]
        NG --> N2[Task Node B]
        NG --> N3[Task Node C]
        N1 -->|dependency| N3
        N2 -->|dependency| N3
    end

    NG -->|dispatches to| TM[Tool Manager]

    subgraph Tools
        WB[Web Browser - Playwright]
        DT[Desktop - PyAutoGUI]
        FI[File I/O]
        CE[Code Executor - Docker sandbox]
        LLM[LLM APIs - Gemini / GPT / Claude]
        DB[(MongoDB)]
        EM[Email / Social]
    end

    TM --> WB & DT & FI & CE & LLM & DB & EM

    NG -->|WebSocket :8765| Viz[Real-time Graph Visualizer]

    style API fill:#4A90D9,color:#fff
    style NG fill:#E67E22,color:#fff
    style TM fill:#27AE60,color:#fff
```

### How a Task Flows

```mermaid
sequenceDiagram
    participant U as User
    participant A as API Gateway
    participant O as Orchestrator
    participant P as Planning Module
    participant N as NeuronGraph
    participant T as Tool Manager
    participant V as Visualizer

    U->>A: POST /task {message}
    A->>O: process_task()
    O->>P: create_plan()
    P-->>O: DAG of AtomicTasks
    O->>N: build graph & execute
    loop For each ready node
        N->>T: execute tool
        T-->>N: result
        N->>V: WebSocket update
    end
    N-->>O: aggregated results
    O-->>A: TaskResponse
    A-->>U: JSON result
```

### Cognitive Module Pipeline

```mermaid
flowchart LR
    Input[Task Input] --> Perception
    Perception -->|modality detection| Reasoning
    Reasoning -->|analysis + context| Planning
    Planning -->|atomic subtasks| Execution
    Execution -->|results| Learning
    Learning -->|feedback loop| Memory[(Memory Store)]
    Memory -.->|retrieval| Reasoning
    Knowledge[(Knowledge Graph\nRDFLib)] -.->|facts| Reasoning
```

---

## Quick Start

### Option 1: Docker Compose (recommended)

```bash
# Clone and configure
git clone https://github.com/kamalkalwa/visgen-brain.git
cd visgen-brain
cp .env.example .env
# Edit .env with your API keys (at minimum GOOGLE_API_KEY and JWT_SECRET_KEY)

# Launch everything
docker compose up --build
```

This starts:
- **Brain API** on `http://localhost:8000` (with Swagger docs at `/docs`)
- **RabbitMQ Management** on `http://localhost:15672` (guest/guest)
- **MongoDB** on `localhost:27017`
- **NeuronGraph Visualizer** WebSocket on `ws://localhost:8765`

### Option 2: Local Development

```bash
# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Start infrastructure (requires Docker)
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management-alpine
docker run -d --name mongodb -p 27017:27017 mongo:7

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Run the server
python main.py
```

---

## API

The server starts at `http://localhost:8000`. Interactive Swagger docs are available at [`/docs`](http://localhost:8000/docs).

| Endpoint   | Method | Auth     | Description                              |
|------------|--------|----------|------------------------------------------|
| `/health`  | GET    | None     | Health check — uptime monitors, LBs      |
| `/token`   | POST   | None     | Authenticate, receive JWT                 |
| `/chat`    | POST   | JWT      | Send a chat message for processing        |
| `/task`    | POST   | JWT      | Submit a task for autonomous execution    |
| `/status`  | GET    | JWT      | Get cognitive module status               |

### Example

```bash
# Get a token
TOKEN=$(curl -s -X POST http://localhost:8000/token \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your-password"}' | jq -r .access_token)

# Submit a task
curl -X POST http://localhost:8000/task \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"module":"planning","data":{"description":"Research latest AI safety papers"}}'

# Check health (no auth required)
curl http://localhost:8000/health
```

---

## Project Structure

```
visgen-brain/
├── main.py                        # Entry point
├── api_gateway.py                 # FastAPI REST API + JWT auth
├── docker-compose.yml             # Full-stack deployment
├── Dockerfile                     # Production container
│
├── integration/                   # Core cognitive layer
│   ├── module_orchestrator.py     # Inter-module message routing (RabbitMQ)
│   ├── neuron_graph.py            # NeuronGraph DAG engine
│   ├── planning.py                # LLM-powered task decomposition
│   ├── execution.py               # Topological task execution
│   ├── reasoning.py               # Logical reasoning
│   ├── perception.py              # Input modality processing
│   ├── memory.py                  # Memory management
│   ├── knowledge.py               # RDF knowledge graph
│   ├── learning.py                # ML-based learning
│   ├── prompt_engine.py           # LLM prompt templates
│   ├── websocket_server.py        # Real-time graph visualization
│   └── data_models.py             # Pydantic models
│
├── tools/                         # Tool implementations
│   ├── tool_manager.py            # Tool registry & dispatch
│   ├── web_browser.py             # Playwright browser automation
│   ├── desktop.py                 # Desktop interaction (PyAutoGUI)
│   ├── file.py                    # File operations
│   ├── code_executor.py           # Sandboxed code execution
│   ├── source_router.py           # Source selection & routing
│   └── ...                        # Email, database, social media
│
├── work_environment/              # Agent simulation environment
├── python/                        # Helpers and tools adapted from Agent Zero (MIT)
├── docker/                        # Sandbox image, adapted from Agent Zero (MIT)
├── modules/                       # High-level cognitive modules
├── evals/                         # Benchmarking & evaluation
├── docs/                          # Extended documentation
│   ├── ARCHITECTURE.md
│   ├── VISION.md
│   ├── ROADMAP.md
│   └── CONTRIBUTING.md
└── requirements.txt
```

---

## Tech Stack

| Layer           | Technologies                                           |
|-----------------|--------------------------------------------------------|
| **API**         | FastAPI, Uvicorn, JWT (PyJWT), WebSockets              |
| **Orchestration** | RabbitMQ (aio-pika), asyncio                         |
| **LLMs**        | Google Gemini, OpenAI GPT, Anthropic Claude            |
| **Frameworks**  | LangChain, LangGraph, LangSmith                       |
| **Automation**  | Playwright, PyAutoGUI, Selenium                        |
| **Data**        | MongoDB, RDFLib, ChromaDB                              |
| **ML**          | scikit-learn, Transformers, Sentence Transformers      |
| **Observability** | OpenTelemetry, structured logging                    |
| **Infra**       | Docker, Docker Compose                                 |

---

## Documentation

- [Vision & Mission](docs/VISION.md) — why this project exists
- [Technical Architecture](docs/ARCHITECTURE.md) — deep dive into internals
- [Roadmap](docs/ROADMAP.md) — what's planned
- [Contributing](docs/CONTRIBUTING.md) — how to contribute

---

## License

Proprietary, all rights reserved, except third-party code. `python/` and `docker/` are adapted from [Agent Zero](https://github.com/agent0ai/agent-zero) and stay under its MIT License; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
