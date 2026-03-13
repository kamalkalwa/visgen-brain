"""Detection of repetitive action loops in agent execution."""

from collections import deque
from typing import List, Optional, Tuple


class LoopDetected(Exception):
    """Raised when a loop is detected in agent actions."""
    def __init__(self, loop_type: str, pattern: List[str]):
        self.loop_type = loop_type
        self.pattern = pattern
        super().__init__(f"{loop_type} loop detected: {pattern}")


class LoopDetector:
    """
    Detects repetitive action patterns that indicate the agent is stuck.

    Detection strategies:
    1. Exact repeat: Same action repeated N times consecutively
    2. Cycle detection: Short repeating cycles (e.g., A->B->A->B)
    """

    def __init__(self, window_size: int = 20, repeat_threshold: int = 3, cycle_max_length: int = 5):
        self.window_size = window_size
        self.repeat_threshold = repeat_threshold
        self.cycle_max_length = cycle_max_length
        self._history: deque = deque(maxlen=window_size)

    def record_action(self, action: str) -> Optional[Tuple[str, List[str]]]:
        """
        Record an action and check for loops.

        Returns None if no loop detected, or (loop_type, pattern) if detected.
        """
        self._history.append(action)

        # Check for exact repeats
        repeat = self._check_exact_repeat()
        if repeat is not None:
            return repeat

        # Check for cycles
        cycle = self._check_cycle()
        if cycle is not None:
            return cycle

        return None

    def _check_exact_repeat(self) -> Optional[Tuple[str, List[str]]]:
        """Check if the same action was repeated consecutively."""
        if len(self._history) < self.repeat_threshold:
            return None

        recent = list(self._history)[-self.repeat_threshold:]
        if all(a == recent[0] for a in recent):
            return ("exact_repeat", [recent[0]])
        return None

    def _check_cycle(self) -> Optional[Tuple[str, List[str]]]:
        """Check for short repeating cycles in recent history."""
        history = list(self._history)
        if len(history) < 4:
            return None

        for cycle_len in range(2, min(self.cycle_max_length + 1, len(history) // 2 + 1)):
            # Need at least 2 full repetitions of the cycle
            needed = cycle_len * 2
            if len(history) < needed:
                continue

            tail = history[-needed:]
            pattern = tail[:cycle_len]
            is_cycle = True
            for i in range(cycle_len, needed):
                if tail[i] != pattern[i % cycle_len]:
                    is_cycle = False
                    break

            if is_cycle:
                return ("cycle", pattern)

        return None

    def reset(self):
        """Clear action history."""
        self._history.clear()

    @property
    def history(self) -> List[str]:
        """Get current action history."""
        return list(self._history)
