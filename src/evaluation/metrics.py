from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List

from src.evaluation.runner import EvalResult


class EvalMetrics:
    """Compute aggregate metrics from evaluation results."""

    @staticmethod
    def compute(results: List[EvalResult]) -> dict:
        """Compute aggregate metrics from a list of evaluation results.

        Returns a dict containing:
        - overall_success_rate
        - success_rate_by_category
        - success_rate_by_difficulty
        - avg_cost_per_task
        - avg_steps_per_task
        - avg_time_per_task
        - cost_adjusted_success_rate (success_rate / avg_cost)
        - total_cost
        - total_tasks
        - tools_frequency (which tools used most)
        """
        if not results:
            return {
                "overall_success_rate": 0.0,
                "success_rate_by_category": {},
                "success_rate_by_difficulty": {},
                "avg_cost_per_task": 0.0,
                "avg_steps_per_task": 0.0,
                "avg_time_per_task": 0.0,
                "cost_adjusted_success_rate": 0.0,
                "total_cost": 0.0,
                "total_tasks": 0,
                "tools_frequency": {},
            }

        total = len(results)
        successes = sum(1 for r in results if r.success)
        overall_success_rate = successes / total

        # Per-category success rate -------------------------------------------
        category_counts: Dict[str, List[bool]] = defaultdict(list)
        difficulty_counts: Dict[str, List[bool]] = defaultdict(list)

        for r in results:
            # We rely on task_id prefix convention or metadata; since the
            # result doesn't carry category/difficulty directly, we parse
            # them from a mapping keyed on task_id if available.
            # For robustness, we store them in metadata during run_task.
            cat = r.criteria_results  # placeholder – we use a helper below
            # We'll iterate once more below with a helper.
            pass

        # Build helpers from task_id prefixes (convention: category prefix
        # before first underscore, e.g. "file_crud_01").  These are best-effort.
        # Callers who need precise per-category stats should supply task metadata.
        category_success: Dict[str, List[bool]] = defaultdict(list)
        difficulty_success: Dict[str, List[bool]] = defaultdict(list)

        # We cannot know category/difficulty from EvalResult alone.  The
        # canonical way is to pair results with their EvalTask definitions.
        # Provide a helper class method for that.

        # Aggregate numeric metrics -------------------------------------------
        total_cost = sum(r.total_cost_usd for r in results)
        avg_cost = total_cost / total
        avg_steps = sum(r.steps_taken for r in results) / total
        avg_time = sum(r.wall_time_seconds for r in results) / total

        cost_adjusted = overall_success_rate / avg_cost if avg_cost > 0 else 0.0

        # Tool frequency
        tool_counter: Counter[str] = Counter()
        for r in results:
            tool_counter.update(r.tools_used)

        return {
            "overall_success_rate": round(overall_success_rate, 4),
            "success_rate_by_category": dict(
                EvalMetrics._rate_by_group(results, "category")
            ),
            "success_rate_by_difficulty": dict(
                EvalMetrics._rate_by_group(results, "difficulty")
            ),
            "avg_cost_per_task": round(avg_cost, 6),
            "avg_steps_per_task": round(avg_steps, 2),
            "avg_time_per_task": round(avg_time, 3),
            "cost_adjusted_success_rate": round(cost_adjusted, 4),
            "total_cost": round(total_cost, 6),
            "total_tasks": total,
            "tools_frequency": dict(tool_counter.most_common()),
        }

    @staticmethod
    def compute_with_tasks(
        results: List[EvalResult], tasks: List["EvalTask"]  # noqa: F821
    ) -> dict:
        """Compute metrics with full task metadata for accurate per-category and
        per-difficulty breakdowns.
        """
        from src.evaluation.task_definition import EvalTask as _EvalTask  # noqa: F811

        base = EvalMetrics.compute(results)

        task_map = {t.id: t for t in tasks}

        category_success: Dict[str, List[bool]] = defaultdict(list)
        difficulty_success: Dict[str, List[bool]] = defaultdict(list)

        for r in results:
            task = task_map.get(r.task_id)
            if task:
                category_success[task.category.value].append(r.success)
                difficulty_success[task.difficulty.value].append(r.success)

        base["success_rate_by_category"] = {
            k: round(sum(v) / len(v), 4) for k, v in category_success.items()
        }
        base["success_rate_by_difficulty"] = {
            k: round(sum(v) / len(v), 4) for k, v in difficulty_success.items()
        }
        return base

    @staticmethod
    def _rate_by_group(
        results: List[EvalResult], group_key: str
    ) -> Dict[str, float]:
        """Derive success rate by grouping on task_id prefix conventions.

        Uses best-effort heuristic: first token of task_id maps to category,
        and score brackets map to difficulty.  For precise grouping, use
        ``compute_with_tasks`` instead.
        """
        groups: Dict[str, List[bool]] = defaultdict(list)

        for r in results:
            if group_key == "category":
                # Convention: first token before digit sequence
                parts = r.task_id.rsplit("_", 1)
                key = parts[0] if len(parts) > 1 else r.task_id
            else:
                # Group by score bracket as a proxy for difficulty
                if r.score >= 0.8:
                    key = "high"
                elif r.score >= 0.4:
                    key = "medium"
                else:
                    key = "low"
            groups[key].append(r.success)

        return {k: round(sum(v) / len(v), 4) for k, v in groups.items()}

    @staticmethod
    def compare(
        baseline: List[EvalResult], current: List[EvalResult]
    ) -> dict:
        """Compare two eval runs and show improvements/regressions.

        Returns dict with deltas for each metric.  Positive values indicate
        improvement; negative values indicate regression.
        """
        base_metrics = EvalMetrics.compute(baseline)
        curr_metrics = EvalMetrics.compute(current)

        numeric_keys = [
            "overall_success_rate",
            "avg_cost_per_task",
            "avg_steps_per_task",
            "avg_time_per_task",
            "cost_adjusted_success_rate",
            "total_cost",
            "total_tasks",
        ]

        deltas: dict = {}
        for key in numeric_keys:
            base_val = base_metrics.get(key, 0.0)
            curr_val = curr_metrics.get(key, 0.0)
            deltas[key] = {
                "baseline": base_val,
                "current": curr_val,
                "delta": round(curr_val - base_val, 6),
            }

        # Per-category deltas
        all_categories = set(base_metrics.get("success_rate_by_category", {})) | set(
            curr_metrics.get("success_rate_by_category", {})
        )
        category_deltas: Dict[str, dict] = {}
        for cat in sorted(all_categories):
            b = base_metrics["success_rate_by_category"].get(cat, 0.0)
            c = curr_metrics["success_rate_by_category"].get(cat, 0.0)
            category_deltas[cat] = {"baseline": b, "current": c, "delta": round(c - b, 4)}

        deltas["success_rate_by_category"] = category_deltas

        # Summary flags
        sr_delta = curr_metrics["overall_success_rate"] - base_metrics["overall_success_rate"]
        deltas["improved"] = sr_delta > 0
        deltas["regressed"] = sr_delta < 0

        return deltas

    @staticmethod
    def format_report(metrics: dict) -> str:
        """Format metrics as a human-readable report string."""
        lines: List[str] = []
        lines.append("=" * 60)
        lines.append("  EVALUATION REPORT")
        lines.append("=" * 60)
        lines.append("")

        lines.append(f"Total tasks:              {metrics.get('total_tasks', 0)}")
        lines.append(
            f"Overall success rate:     {metrics.get('overall_success_rate', 0.0):.1%}"
        )
        lines.append(f"Total cost:               ${metrics.get('total_cost', 0.0):.4f}")
        lines.append(
            f"Avg cost per task:        ${metrics.get('avg_cost_per_task', 0.0):.4f}"
        )
        lines.append(
            f"Avg steps per task:       {metrics.get('avg_steps_per_task', 0.0):.1f}"
        )
        lines.append(
            f"Avg time per task:        {metrics.get('avg_time_per_task', 0.0):.1f}s"
        )
        lines.append(
            f"Cost-adjusted success:    {metrics.get('cost_adjusted_success_rate', 0.0):.4f}"
        )
        lines.append("")

        # Per-category breakdown
        by_cat = metrics.get("success_rate_by_category", {})
        if by_cat:
            lines.append("Success rate by category:")
            for cat, rate in sorted(by_cat.items()):
                lines.append(f"  {cat:<30s} {rate:.1%}")
            lines.append("")

        # Per-difficulty breakdown
        by_diff = metrics.get("success_rate_by_difficulty", {})
        if by_diff:
            lines.append("Success rate by difficulty:")
            for diff, rate in sorted(by_diff.items()):
                lines.append(f"  {diff:<30s} {rate:.1%}")
            lines.append("")

        # Tool frequency
        tools = metrics.get("tools_frequency", {})
        if tools:
            lines.append("Tool usage frequency:")
            for tool, count in sorted(tools.items(), key=lambda x: -x[1]):
                lines.append(f"  {tool:<30s} {count}")
            lines.append("")

        lines.append("=" * 60)
        return "\n".join(lines)
