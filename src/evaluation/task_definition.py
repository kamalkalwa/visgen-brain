from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List

from pydantic import BaseModel


class TaskDifficulty(Enum):
    LEVEL_1 = "level_1"  # Simple, single-step
    LEVEL_2 = "level_2"  # Multi-step, single tool
    LEVEL_3 = "level_3"  # Complex, multi-tool, reasoning


class TaskCategory(Enum):
    FILE_OPS = "file_operations"
    WEB_SEARCH = "web_search"
    CODE_GEN = "code_generation"
    MULTI_STEP = "multi_step"
    REASONING = "reasoning"
    BROWSER = "browser_automation"


class EvalTask(BaseModel):
    id: str
    description: str
    category: TaskCategory
    difficulty: TaskDifficulty
    expected_outcome: str
    validation_criteria: List[str] = []  # List of checks to verify success
    max_cost_usd: float = 0.50
    max_steps: int = 30
    max_time_seconds: int = 300
    required_tools: List[str] = []
    setup_commands: List[str] = []  # Commands to run before task
    cleanup_commands: List[str] = []  # Commands to run after task
    metadata: Dict[str, Any] = {}
