from __future__ import annotations

import csv
import json
import os
from typing import List, Optional

from src.evaluation.metrics import EvalMetrics
from src.evaluation.runner import EvalResult
from src.evaluation.suite import EvalSuite


class EvalReporter:
    """Generate evaluation reports in various formats."""

    def __init__(
        self,
        results: List[EvalResult],
        suite: Optional[EvalSuite] = None,
    ) -> None:
        self.results = results
        self.suite = suite

    # ------------------------------------------------------------------
    # JSON
    # ------------------------------------------------------------------

    def to_json(self) -> str:
        """Export results and metrics as JSON."""
        metrics = self._compute_metrics()
        payload = {
            "metrics": metrics,
            "results": [r.model_dump() for r in self.results],
        }
        return json.dumps(payload, indent=2, default=str)

    # ------------------------------------------------------------------
    # Markdown
    # ------------------------------------------------------------------

    def to_markdown(self) -> str:
        """Generate markdown report with tables and summaries."""
        metrics = self._compute_metrics()
        lines: List[str] = []

        lines.append("# Evaluation Report\n")

        # Summary section
        lines.append("## Summary\n")
        lines.append(f"| Metric | Value |")
        lines.append(f"|--------|-------|")
        lines.append(f"| Total tasks | {metrics['total_tasks']} |")
        lines.append(
            f"| Overall success rate | {metrics['overall_success_rate']:.1%} |"
        )
        lines.append(f"| Total cost | ${metrics['total_cost']:.4f} |")
        lines.append(f"| Avg cost / task | ${metrics['avg_cost_per_task']:.4f} |")
        lines.append(f"| Avg steps / task | {metrics['avg_steps_per_task']:.1f} |")
        lines.append(f"| Avg time / task | {metrics['avg_time_per_task']:.1f}s |")
        lines.append(
            f"| Cost-adjusted success | {metrics['cost_adjusted_success_rate']:.4f} |"
        )
        lines.append("")

        # By category
        by_cat = metrics.get("success_rate_by_category", {})
        if by_cat:
            lines.append("## Success Rate by Category\n")
            lines.append("| Category | Success Rate |")
            lines.append("|----------|-------------|")
            for cat, rate in sorted(by_cat.items()):
                lines.append(f"| {cat} | {rate:.1%} |")
            lines.append("")

        # By difficulty
        by_diff = metrics.get("success_rate_by_difficulty", {})
        if by_diff:
            lines.append("## Success Rate by Difficulty\n")
            lines.append("| Difficulty | Success Rate |")
            lines.append("|------------|-------------|")
            for diff, rate in sorted(by_diff.items()):
                lines.append(f"| {diff} | {rate:.1%} |")
            lines.append("")

        # Individual results table
        lines.append("## Individual Results\n")
        lines.append(
            "| Task ID | Success | Score | Cost | Steps | Time (s) | Error |"
        )
        lines.append(
            "|---------|---------|-------|------|-------|----------|-------|"
        )
        for r in self.results:
            success_icon = "PASS" if r.success else "FAIL"
            error_text = r.error[:50] if r.error else ""
            lines.append(
                f"| {r.task_id} | {success_icon} | {r.score:.2f} "
                f"| ${r.total_cost_usd:.4f} | {r.steps_taken} "
                f"| {r.wall_time_seconds:.1f} | {error_text} |"
            )
        lines.append("")

        # Tool usage
        tools = metrics.get("tools_frequency", {})
        if tools:
            lines.append("## Tool Usage\n")
            lines.append("| Tool | Count |")
            lines.append("|------|-------|")
            for tool, count in sorted(tools.items(), key=lambda x: -x[1]):
                lines.append(f"| {tool} | {count} |")
            lines.append("")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # CSV
    # ------------------------------------------------------------------

    def to_csv(self, path: str) -> None:
        """Export results as CSV file."""
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

        fieldnames = [
            "task_id",
            "success",
            "score",
            "actual_outcome",
            "steps_taken",
            "total_tokens",
            "total_cost_usd",
            "wall_time_seconds",
            "tools_used",
            "error",
        ]

        with open(path, "w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for r in self.results:
                row = r.model_dump()
                row["tools_used"] = ";".join(row.get("tools_used", []))
                # Only write declared fieldnames
                writer.writerow({k: row[k] for k in fieldnames})

    # ------------------------------------------------------------------
    # Baseline management
    # ------------------------------------------------------------------

    def save_baseline(self, path: str) -> None:
        """Save results as baseline for future comparison."""
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        payload = [r.model_dump() for r in self.results]
        with open(path, "w") as fh:
            json.dump(payload, fh, indent=2, default=str)

    @staticmethod
    def load_baseline(path: str) -> List[EvalResult]:
        """Load previous baseline results."""
        with open(path, "r") as fh:
            data = json.load(fh)
        return [EvalResult(**item) for item in data]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _compute_metrics(self) -> dict:
        """Compute metrics, using task metadata if a suite is available."""
        if self.suite is not None:
            return EvalMetrics.compute_with_tasks(
                self.results, self.suite.get_tasks()
            )
        return EvalMetrics.compute(self.results)
