from __future__ import annotations

import asyncio
import logging
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel

from src.evaluation.task_definition import EvalTask

logger = logging.getLogger(__name__)


class EvalResult(BaseModel):
    task_id: str
    success: bool
    score: float = 0.0  # 0.0 to 1.0
    actual_outcome: str = ""
    steps_taken: int = 0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    wall_time_seconds: float = 0.0
    tools_used: List[str] = []
    error: str = ""
    criteria_results: Dict[str, bool] = {}  # criterion -> pass/fail


class EvalRunner:
    """Execute evaluation tasks and collect results."""

    def __init__(self, agent: Any = None, cost_tracker: Any = None):
        self.agent = agent
        self.cost_tracker = cost_tracker
        self._results: List[EvalResult] = []

    async def run_task(self, task: EvalTask) -> EvalResult:
        """Execute a single eval task and evaluate the result.

        1. Run setup commands
        2. Execute task via agent
        3. Validate outcome against criteria
        4. Record metrics
        5. Run cleanup
        6. Return result
        """
        start_time = time.monotonic()

        # Run setup commands
        for cmd in task.setup_commands:
            try:
                subprocess.run(
                    cmd,
                    shell=True,
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                logger.warning("Setup command failed for task %s: %s", task.id, exc)

        actual_outcome = ""
        steps_taken = 0
        total_tokens = 0
        total_cost = 0.0
        tools_used: List[str] = []
        error = ""

        try:
            if self.agent is None:
                raise RuntimeError("No agent configured for EvalRunner")

            # Reset cost tracker for this task if available
            initial_cost = 0.0
            if self.cost_tracker is not None and hasattr(self.cost_tracker, "total_cost"):
                initial_cost = self.cost_tracker.total_cost

            # Execute the task via agent
            # The agent is expected to expose an async method that accepts a task
            # description and returns a result dict with keys:
            #   outcome (str), steps (int), tokens (int), tools (list[str])
            result = await asyncio.wait_for(
                self._execute_via_agent(task),
                timeout=task.max_time_seconds,
            )

            actual_outcome = result.get("outcome", "")
            steps_taken = result.get("steps", 0)
            total_tokens = result.get("tokens", 0)
            tools_used = result.get("tools", [])

            # Derive cost from cost tracker if available
            if self.cost_tracker is not None and hasattr(self.cost_tracker, "total_cost"):
                total_cost = self.cost_tracker.total_cost - initial_cost
            else:
                total_cost = result.get("cost", 0.0)

        except asyncio.TimeoutError:
            error = f"Task timed out after {task.max_time_seconds}s"
            logger.error("Task %s timed out", task.id)
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
            logger.exception("Task %s failed: %s", task.id, exc)

        wall_time = time.monotonic() - start_time

        # Validate outcome against criteria
        success, criteria_results = await self._validate_outcome(task, actual_outcome)

        # Compute score as the fraction of criteria passed
        if criteria_results:
            score = sum(1 for v in criteria_results.values() if v) / len(criteria_results)
        else:
            score = 1.0 if success else 0.0

        # Override success to False if budget / step limits were exceeded
        if total_cost > task.max_cost_usd:
            success = False
            error = error or f"Cost exceeded: ${total_cost:.4f} > ${task.max_cost_usd:.4f}"
        if steps_taken > task.max_steps:
            success = False
            error = error or f"Steps exceeded: {steps_taken} > {task.max_steps}"

        # Run cleanup commands
        for cmd in task.cleanup_commands:
            try:
                subprocess.run(
                    cmd,
                    shell=True,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
            except subprocess.TimeoutExpired:
                logger.warning("Cleanup command timed out for task %s", task.id)

        eval_result = EvalResult(
            task_id=task.id,
            success=success,
            score=score,
            actual_outcome=actual_outcome,
            steps_taken=steps_taken,
            total_tokens=total_tokens,
            total_cost_usd=total_cost,
            wall_time_seconds=round(wall_time, 3),
            tools_used=tools_used,
            error=error,
            criteria_results=criteria_results,
        )

        self._results.append(eval_result)
        return eval_result

    async def run_suite(
        self, tasks: List[EvalTask], parallel: bool = False
    ) -> List[EvalResult]:
        """Run a suite of eval tasks."""
        results: List[EvalResult] = []

        if parallel:
            results = await asyncio.gather(
                *(self.run_task(task) for task in tasks),
                return_exceptions=False,
            )
        else:
            for task in tasks:
                result = await self.run_task(task)
                results.append(result)

        return results

    async def _execute_via_agent(self, task: EvalTask) -> Dict[str, Any]:
        """Execute a task through the configured agent.

        The agent can implement any of the following interfaces (checked in order):
        1. ``agent.run_eval(task)`` — receives the full EvalTask
        2. ``agent.run(description)`` — receives the task description string
        3. ``agent.execute(description)`` — alternative name
        4. ``agent(description)`` — callable agent

        The method is expected to return a dict with optional keys:
            outcome (str), steps (int), tokens (int), tools (list[str]), cost (float)
        If the agent returns a plain string it is treated as the outcome.
        """
        raw: Any = None

        if hasattr(self.agent, "run_eval"):
            raw = await self._maybe_await(self.agent.run_eval(task))
        elif hasattr(self.agent, "run"):
            raw = await self._maybe_await(self.agent.run(task.description))
        elif hasattr(self.agent, "execute"):
            raw = await self._maybe_await(self.agent.execute(task.description))
        elif callable(self.agent):
            raw = await self._maybe_await(self.agent(task.description))
        else:
            raise TypeError(
                f"Agent of type {type(self.agent).__name__} does not expose a "
                "supported interface (run_eval, run, execute, or __call__)"
            )

        if isinstance(raw, str):
            return {"outcome": raw}
        if isinstance(raw, dict):
            return raw
        return {"outcome": str(raw)}

    @staticmethod
    async def _maybe_await(value: Any) -> Any:
        """Await the value if it is a coroutine, otherwise return it directly."""
        if asyncio.iscoroutine(value) or asyncio.isfuture(value):
            return await value
        return value

    async def _validate_outcome(
        self, task: EvalTask, actual_outcome: str
    ) -> Tuple[bool, Dict[str, bool]]:
        """Validate actual outcome against expected criteria.

        Each criterion in ``task.validation_criteria`` is checked by looking for
        a case-insensitive substring match of the criterion keywords inside the
        actual outcome.  If no criteria are defined, the expected outcome string
        is used as a single criterion.

        Returns (overall_success, per_criterion_results).
        """
        criteria = task.validation_criteria or [task.expected_outcome]
        results: Dict[str, bool] = {}

        outcome_lower = actual_outcome.lower()

        for criterion in criteria:
            # Extract significant keywords (words with 4+ chars) from the criterion
            keywords = [
                w.lower()
                for w in criterion.split()
                if len(w) >= 4
            ]
            if keywords:
                passed = all(kw in outcome_lower for kw in keywords)
            else:
                # Fallback: full criterion substring match
                passed = criterion.lower() in outcome_lower
            results[criterion] = passed

        overall = all(results.values()) if results else False
        return overall, results

    def get_results(self) -> List[EvalResult]:
        """Get all results from this runner."""
        return list(self._results)
