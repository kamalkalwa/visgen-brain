"""Detect when an agent is stuck in a loop."""
import logging
from collections import deque
from typing import Optional

logger = logging.getLogger(__name__)


class LoopDetector:
    """Detect repetitive action patterns that indicate the agent is stuck.

    Checks for:
    1. Exact repetition (same action N times in a row)
    2. Short cycles (A->B->A->B or A->B->C->A->B->C)
    3. Oscillation (alternating between two states)

    Usage:
        detector = LoopDetector(window=10, repeat_threshold=3)
        detector.record("search_google")
        detector.record("read_page")
        detector.record("search_google")
        detector.record("read_page")
        detector.record("search_google")
        if detector.is_looping():
            # Agent is stuck, break out
            ...
    """

    def __init__(self, window: int = 15, repeat_threshold: int = 3,
                 max_cycle_length: int = 4):
        self.window = window
        self.repeat_threshold = repeat_threshold
        self.max_cycle_length = max_cycle_length
        self.recent_actions: deque = deque(maxlen=window)
        self._loop_count = 0

    def record(self, action: str):
        """Record an action taken by the agent."""
        self.recent_actions.append(action)

    def is_looping(self) -> bool:
        """Check if the agent appears to be in a loop."""
        if len(self.recent_actions) < self.repeat_threshold:
            return False

        if self._check_exact_repeat():
            return True

        if self._check_short_cycles():
            return True

        return False

    def _check_exact_repeat(self) -> bool:
        """Check if the same action was repeated N times in a row."""
        actions = list(self.recent_actions)
        if len(actions) < self.repeat_threshold:
            return False

        last = actions[-1]
        count = 0
        for action in reversed(actions):
            if action == last:
                count += 1
            else:
                break

        if count >= self.repeat_threshold:
            logger.warning(f"Loop detected: '{last}' repeated {count} times")
            self._loop_count += 1
            return True
        return False

    def _check_short_cycles(self) -> bool:
        """Check for repeating patterns of length 2-max_cycle_length."""
        actions = list(self.recent_actions)

        for cycle_len in range(2, min(self.max_cycle_length + 1, len(actions) // 2 + 1)):
            pattern = actions[-cycle_len:]
            repeats = 0

            for i in range(2, len(actions) // cycle_len + 1):
                start = len(actions) - i * cycle_len
                if start < 0:
                    break
                segment = actions[start:start + cycle_len]
                if segment == pattern:
                    repeats += 1
                else:
                    break

            if repeats >= 2:  # Pattern repeated at least 3 times total
                logger.warning(f"Cycle detected: pattern {pattern} repeated {repeats + 1} times")
                self._loop_count += 1
                return True

        return False

    def get_pattern(self) -> Optional[str]:
        """Get description of the detected loop pattern, if any."""
        if not self.is_looping():
            return None
        actions = list(self.recent_actions)
        return f"Last {len(actions)} actions: {' -> '.join(actions[-6:])}"

    @property
    def loop_count(self) -> int:
        """Number of times a loop has been detected."""
        return self._loop_count

    def reset(self):
        """Clear history and reset detector."""
        self.recent_actions.clear()
        self._loop_count = 0
