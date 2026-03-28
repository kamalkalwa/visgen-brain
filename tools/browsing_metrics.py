"""Browsing metrics collection for web browsing tasks."""

import json
import os
import time
import threading
from contextlib import contextmanager

from utils.logger import logger


class _TaskTracker:
    """Mutable state bag yielded by the task_tracker context manager."""

    def __init__(self):
        self.steps: int = 0
        self.source: str = ""
        self._success: bool = False
        self._failed: bool = False
        self.error: str = None

    def set_steps(self, n: int):
        self.steps = n

    def set_source(self, s: str):
        self.source = s

    def succeed(self):
        self._success = True

    def fail(self, error_msg: str):
        self._failed = True
        self.error = error_msg


class BrowsingMetrics:
    """Thread-safe browsing metrics collector."""

    def __init__(self):
        self._lock = threading.Lock()
        self._data = self._empty_data()

    @staticmethod
    def _empty_data() -> dict:
        return {
            "total_tasks": 0,
            "successful_tasks": 0,
            "failed_tasks": 0,
            "total_steps": 0,
            "total_duration": 0.0,
            "source_usage": {"ddg_api": 0, "browser": 0},
            "source_success": {"ddg_api": 0, "browser": 0},
            "errors": [],
        }

    # -- context manager -------------------------------------------------

    @contextmanager
    def task_tracker(self, strategy: str):
        tracker = _TaskTracker()
        start = time.time()
        try:
            yield tracker
        finally:
            duration = time.time() - start
            success = tracker._success and not tracker._failed
            self.record_task(
                strategy=strategy,
                source=tracker.source,
                success=success,
                steps=tracker.steps,
                duration=duration,
                error=tracker.error,
            )

    # -- manual recording -------------------------------------------------

    def record_task(
        self,
        strategy: str,
        source: str,
        success: bool,
        steps: int,
        duration: float,
        error: str = None,
    ):
        with self._lock:
            self._data["total_tasks"] += 1
            self._data["total_steps"] += steps
            self._data["total_duration"] += duration

            if success:
                self._data["successful_tasks"] += 1
            else:
                self._data["failed_tasks"] += 1

            if source:
                self._data["source_usage"].setdefault(source, 0)
                self._data["source_usage"][source] += 1
                if success:
                    self._data["source_success"].setdefault(source, 0)
                    self._data["source_success"][source] += 1

            if error:
                self._data["errors"].append(error)
                self._data["errors"] = self._data["errors"][-20:]

    # -- reporting --------------------------------------------------------

    def get_summary(self) -> dict:
        with self._lock:
            d = self._data
            total = d["total_tasks"] or 1  # avoid division by zero

            source_success_rate = {}
            for src, count in d["source_usage"].items():
                if count:
                    source_success_rate[src] = round(
                        d["source_success"].get(src, 0) / count * 100, 2
                    )
                else:
                    source_success_rate[src] = 0.0

            return {
                "success_rate": round(d["successful_tasks"] / total * 100, 2),
                "avg_steps_per_task": round(d["total_steps"] / total, 2),
                "avg_duration_seconds": round(d["total_duration"] / total, 2),
                "source_usage": dict(d["source_usage"]),
                "source_success_rate": source_success_rate,
                "recent_errors": list(d["errors"][-5:]),
            }

    def log_summary(self):
        logger.info(f"Browsing metrics summary: {self.get_summary()}")

    # -- persistence ------------------------------------------------------

    def save(self, path: str = "logs/browsing_metrics.json"):
        with self._lock:
            data = json.loads(json.dumps(self._data))
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    def load(self, path: str = "logs/browsing_metrics.json"):
        if not os.path.exists(path):
            return
        with open(path, "r") as f:
            data = json.load(f)
        with self._lock:
            self._data = data


# Module-level singleton
metrics = BrowsingMetrics()
