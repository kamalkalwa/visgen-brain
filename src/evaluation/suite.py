from __future__ import annotations

from collections import Counter
from typing import Dict, List, Optional

import yaml

from src.evaluation.task_definition import EvalTask, TaskCategory, TaskDifficulty


class EvalSuite:
    """Manage and load evaluation task suites."""

    def __init__(self) -> None:
        self._tasks: List[EvalTask] = []

    def add_task(self, task: EvalTask) -> None:
        """Add a task to the suite."""
        self._tasks.append(task)

    def load_from_yaml(self, path: str) -> None:
        """Load tasks from a YAML file.

        Expected format::

            tasks:
              - id: "task_id"
                description: "..."
                category: "file_operations"
                difficulty: "level_1"
                expected_outcome: "..."
                ...
        """
        with open(path, "r") as fh:
            data = yaml.safe_load(fh)

        task_list = data if isinstance(data, list) else data.get("tasks", [])
        self.load_from_dict(task_list)

    def load_from_dict(self, data: List[dict]) -> None:
        """Load tasks from a list of dicts.

        String values for ``category`` and ``difficulty`` are automatically
        resolved to the corresponding enum members.
        """
        for item in data:
            item = dict(item)  # shallow copy to avoid mutating the caller's data

            # Resolve category string -> enum
            cat_val = item.get("category")
            if isinstance(cat_val, str):
                item["category"] = _resolve_category(cat_val)

            # Resolve difficulty string -> enum
            diff_val = item.get("difficulty")
            if isinstance(diff_val, str):
                item["difficulty"] = _resolve_difficulty(diff_val)

            self._tasks.append(EvalTask(**item))

    def filter(
        self,
        category: Optional[TaskCategory] = None,
        difficulty: Optional[TaskDifficulty] = None,
        max_cost: Optional[float] = None,
    ) -> List[EvalTask]:
        """Filter tasks by criteria."""
        result: List[EvalTask] = []
        for task in self._tasks:
            if category is not None and task.category != category:
                continue
            if difficulty is not None and task.difficulty != difficulty:
                continue
            if max_cost is not None and task.max_cost_usd > max_cost:
                continue
            result.append(task)
        return result

    def get_tasks(self) -> List[EvalTask]:
        """Get all tasks."""
        return list(self._tasks)

    def summary(self) -> dict:
        """Get suite summary: count by category, difficulty, etc."""
        cat_counter: Counter[str] = Counter()
        diff_counter: Counter[str] = Counter()
        tool_counter: Counter[str] = Counter()

        for task in self._tasks:
            cat_counter[task.category.value] += 1
            diff_counter[task.difficulty.value] += 1
            tool_counter.update(task.required_tools)

        return {
            "total_tasks": len(self._tasks),
            "by_category": dict(cat_counter),
            "by_difficulty": dict(diff_counter),
            "required_tools": dict(tool_counter.most_common()),
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_category(value: str) -> TaskCategory:
    """Resolve a string to a TaskCategory enum member.

    Accepts either the enum *name* (``FILE_OPS``) or its *value*
    (``file_operations``).
    """
    # Try by name first
    try:
        return TaskCategory[value.upper()]
    except KeyError:
        pass
    # Try by value
    for member in TaskCategory:
        if member.value == value:
            return member
    raise ValueError(f"Unknown TaskCategory: {value!r}")


def _resolve_difficulty(value: str) -> TaskDifficulty:
    """Resolve a string to a TaskDifficulty enum member."""
    try:
        return TaskDifficulty[value.upper()]
    except KeyError:
        pass
    for member in TaskDifficulty:
        if member.value == value:
            return member
    raise ValueError(f"Unknown TaskDifficulty: {value!r}")
