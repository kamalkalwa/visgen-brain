# Contributing

## Getting Started

### Prerequisites

- Python 3.10+
- RabbitMQ (for inter-module messaging)
- MongoDB (for persistence)
- Playwright browsers (`playwright install`)
- API keys: Google Gemini, OpenAI, Anthropic (at least one)

### Setup

```bash
# Clone the repo
git clone <repo-url>
cd visgen-ai-brain

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
playwright install

# Set up environment
cp .env.example .env
# Edit .env with your API keys

# Run
python main.py
```

### Running Tests

```bash
pytest tests/ -v --cov=integration --cov=tools
```

---

## Project Structure Guide

### Where to make changes

| I want to... | Look at... |
|--------------|-----------|
| Add a new tool | `tools/base.py` (interface), `tools/tool_manager.py` (registry), create `tools/my_tool.py` |
| Modify task planning | `integration/planning.py`, `integration/prompt_engine.py` |
| Change task execution logic | `integration/neuron_graph.py` (NeuronNode.run, NeuronGraph.execute_next_node) |
| Add a new cognitive module | `integration/` (create module), `integration/module_orchestrator.py` (register it) |
| Modify API endpoints | `api_gateway.py` |
| Change data models | `integration/data_models.py` |
| Update the graph visualizer | `templates/graph_visualizer.html`, `integration/websocket_server.py` |
| Modify work simulation | `work_environment/` |

### Adding a New Tool

1. Create `tools/my_tool.py`:

```python
from tools.base import BaseTool

class MyTool(BaseTool):
    name = "my_tool"
    description = "What this tool does"

    async def execute(self, action: dict) -> dict:
        # Implement tool logic
        result = do_something(action)
        return {"status": "success", "data": result}
```

2. Register in `tools/tool_manager.py`:

```python
from tools.my_tool import MyTool

# In ToolManager.__init__:
self.tools["my_tool"] = MyTool()
```

3. Add to `integration/data_models.py`:

```python
class ToolsAvailable(Enum):
    # ... existing tools
    my_tool = "MyTool"
```

---

## Code Standards

Follow the guidelines in [python-project-guideline.md](../python-project-guideline.md). Key points:

- **Style**: PEP 8, use `black` for formatting
- **Types**: Type hints on all function signatures
- **Naming**: `snake_case` for functions/variables, `PascalCase` for classes, `UPPER_CASE` for constants
- **Imports**: Standard library → third-party → local, absolute imports preferred
- **Errors**: Catch specific exceptions, never bare `except:`
- **Async**: Use `async/await` for I/O-bound operations
- **Logging**: Use `utils.logger.logger`, never `print()` in production code
- **Docstrings**: Google-style for all public classes and functions

---

## Commit Messages

Format: `<type>: <subject>`

Types:
- `feat` — New feature
- `fix` — Bug fix
- `refactor` — Code restructuring without behavior change
- `docs` — Documentation only
- `test` — Adding or updating tests
- `chore` — Build, tooling, dependency changes

Examples:
```
feat: add calendar tool integration
fix: handle cycle detection edge case in NeuronGraph
refactor: extract subtask creation logic from NeuronNode
```

---

## Pull Request Process

1. Create a feature branch from `main`
2. Make focused, small commits
3. Ensure no test regressions
4. Update documentation if adding/changing APIs or tools
5. Open a PR with a clear description of what and why
6. Request review

---

## Architecture Decisions

When proposing significant changes (new modules, data model changes, infrastructure changes), open an issue first to discuss the approach. Include:

- **Problem**: What doesn't work or is missing
- **Proposal**: Your suggested solution
- **Alternatives**: Other approaches you considered
- **Impact**: What existing code/behavior changes
