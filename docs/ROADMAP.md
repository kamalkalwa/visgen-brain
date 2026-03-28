# Roadmap

## Current State (March 2026)

### Completed

- [x] Core cognitive module architecture (perception, reasoning, planning, memory, knowledge, learning)
- [x] NeuronGraph engine with DAG-based task execution
- [x] NeuronNode self-decomposition via LLM
- [x] InterModuleMessage data model and module orchestrator
- [x] Tool Manager with pluggable tool interface
- [x] Web browser agent (Playwright + LangGraph + Gemini)
- [x] Desktop automation tool (PyAutoGUI)
- [x] File, code execution, database, email, social media tools
- [x] Multi-LLM support (Gemini, OpenAI, Anthropic)
- [x] WebSocket-based real-time graph visualization
- [x] FastAPI gateway with JWT authentication
- [x] Work environment simulation (agents, tasks, projects, workflows)
- [x] RDF knowledge graph (rdflib)
- [x] Vector memory store (ChromaDB + Sentence Transformers)
- [x] Prompt engine for LLM-driven planning

### In Progress

- [ ] NeuronGraph self-execution refinement (recursive subtask creation stability)
- [ ] Web browser agent subtask handling improvements
- [ ] End-to-end task execution pipeline hardening

---

## Phase 1: Foundation Hardening (Q2 2026)

**Goal:** Make the existing system reliable and production-ready.

### Stability & Testing
- [ ] Unit tests for all cognitive modules (target: 80% coverage)
- [ ] Integration tests for end-to-end task flows
- [ ] NeuronGraph edge cases: cycle recovery, orphan node cleanup, deadlock detection
- [ ] Retry/backoff tuning for LLM calls and tool executions
- [ ] Error propagation: structured error types across modules

### API & Authentication
- [ ] Replace dummy auth with proper user management (OAuth2 / API keys)
- [ ] Rate limiting on API endpoints
- [ ] Request validation and input sanitization
- [ ] API versioning (`/v1/task`, `/v1/chat`)

### Observability
- [ ] Structured logging (JSON format) with correlation IDs per task
- [ ] Execution trace export (OpenTelemetry spans per NeuronNode)
- [ ] Graph visualization UI polish: zoom, filter by status, node detail panel
- [ ] Task execution history and replay

### Developer Experience
- [ ] `docker-compose.yml` for full local stack (API + RabbitMQ + MongoDB + ChromaDB)
- [ ] `.env.example` with documented variables
- [ ] CLI for submitting tasks without the API (`python cli.py "do something"`)

---

## Phase 2: Intelligent Execution (Q3 2026)

**Goal:** Make the agent smarter about how it plans and executes.

### Planning Improvements
- [ ] Multi-strategy planner: choose between sequential, parallel, and hierarchical decomposition
- [ ] Plan validation: verify tool availability and parameter compatibility before execution
- [ ] Plan caching: reuse plans for similar tasks
- [ ] Human-in-the-loop: pause before execution for user approval of plans

### NeuronGraph Enhancements
- [ ] Parallel node execution: run independent nodes concurrently (async gather)
- [ ] Dynamic re-planning: if a node fails, re-plan remaining graph instead of just retrying
- [ ] Node priority adjustment: learning-based priority updates during execution
- [ ] Resource-aware scheduling: limit concurrent browser/desktop tool usage

### Tool Improvements
- [ ] Web browser: multi-tab support, cookie/session persistence, CAPTCHA handling strategy
- [ ] Code executor: Docker-sandboxed execution with timeout and resource limits
- [ ] File tool: watch mode for file change triggers
- [ ] New tool: Calendar integration (Google Calendar, Outlook)
- [ ] New tool: Slack/Teams messaging
- [ ] New tool: PDF/document processing

### Memory & Context
- [ ] Conversation memory: maintain context across multi-turn interactions
- [ ] Task memory: recall outcomes of previously executed similar tasks
- [ ] Knowledge graph auto-population from task results

---

## Phase 3: Learning & Adaptation (Q4 2026)

**Goal:** The agent gets better over time.

### Experience Learning
- [ ] Task outcome logging: structured records of what worked and what didn't
- [ ] Tool selection model: learn which tools work best for which task types
- [ ] Plan quality scoring: rate plans by execution success rate
- [ ] Failure pattern recognition: detect and avoid repeating past failures

### Model Fine-Tuning
- [ ] Collect planning traces for fine-tuning smaller, faster planning models
- [ ] Train task-specific classifiers for common operation types
- [ ] Embedding-based task similarity for plan reuse

### User Personalization
- [ ] Per-user preference storage (tool preferences, verbosity level, approval thresholds)
- [ ] User feedback loop: thumbs up/down on task results → reinforcement signal
- [ ] Adaptive communication style based on user interaction history

---

## Phase 4: Multi-Agent & Scale (2027 H1)

**Goal:** Multiple agents collaborating on complex goals.

### Multi-Agent System
- [ ] Agent-to-agent communication protocol
- [ ] Task delegation: parent agent assigns subtasks to specialized child agents
- [ ] Shared knowledge graph across agents
- [ ] Conflict resolution when agents compete for shared resources

### Scalability
- [ ] Horizontal scaling: multiple API workers behind load balancer
- [ ] Queue-based task distribution across agent instances
- [ ] Persistent NeuronGraph state (survive restarts)
- [ ] Cloud deployment templates (AWS/GCP)

### Advanced Capabilities
- [ ] Multi-modal input: accept images, PDFs, audio alongside text
- [ ] Long-running tasks: checkpoint and resume execution across sessions
- [ ] Scheduled/recurring tasks with cron-like triggers
- [ ] Webhook integrations: trigger tasks from external events

---

## Phase 5: Platform (2027 H2)

**Goal:** Become a platform others can build on.

### SDK & Extensibility
- [ ] Python SDK for building custom tools
- [ ] Plugin system for custom cognitive modules
- [ ] Webhook-based tool adapters (wrap any API as a tool)
- [ ] Custom prompt template support per tenant

### UI & Dashboard
- [ ] Web dashboard: task submission, progress tracking, history
- [ ] Graph editor: visually build and edit task plans
- [ ] Admin panel: user management, usage analytics, system health

### Enterprise Features
- [ ] Multi-tenant architecture
- [ ] Role-based access control (RBAC)
- [ ] Audit logging for compliance
- [ ] SLA-aware task scheduling

---

## Success Metrics

| Metric | Phase 1 Target | Phase 3 Target | Phase 5 Target |
|--------|---------------|----------------|----------------|
| Task completion rate | 60% | 85% | 95% |
| Avg. planning accuracy | 70% | 85% | 92% |
| Tool execution success | 75% | 90% | 97% |
| End-to-end latency (simple task) | <30s | <15s | <10s |
| Test coverage | 80% | 90% | 95% |
