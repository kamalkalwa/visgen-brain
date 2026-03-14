"""Tests for LoopDetector action pattern detection."""

import pytest
from src.resilience.loop_detector import LoopDetector


class TestExactRepeatDetection:
    """Test detection of exact repeated actions."""

    def test_detects_exact_repeat(self, loop_detector):
        """Should detect when the same action is repeated N times."""
        loop_detector.record("search")
        loop_detector.record("search")
        loop_detector.record("search")

        assert loop_detector.is_looping() is True, "Should detect exact repeat after threshold"

    def test_no_detection_below_threshold(self, loop_detector):
        """Should not detect repeat below threshold."""
        loop_detector.record("search")
        loop_detector.record("search")

        assert loop_detector.is_looping() is False

    def test_different_actions_no_repeat(self, loop_detector):
        """Should not flag different sequential actions as repeats."""
        for action in ["search", "read", "write", "search", "read"]:
            loop_detector.record(action)

        assert loop_detector.is_looping() is False, "Varied actions should not trigger repeat detection"


class TestCycleDetection:
    """Test detection of repeating cycles."""

    def test_detects_two_element_cycle(self):
        """Should detect A->B->A->B->A->B pattern (3 repetitions needed)."""
        detector = LoopDetector(window=20, repeat_threshold=3, max_cycle_length=4)
        for action in ["A", "B", "A", "B", "A", "B"]:
            detector.record(action)

        assert detector.is_looping() is True, "Should detect A->B cycle"

    def test_detects_three_element_cycle(self):
        """Should detect A->B->C->A->B->C->A->B->C pattern."""
        detector = LoopDetector(window=20, repeat_threshold=3, max_cycle_length=4)
        for action in ["A", "B", "C", "A", "B", "C", "A", "B", "C"]:
            detector.record(action)

        assert detector.is_looping() is True, "Should detect A->B->C cycle"

    def test_no_false_positive_on_partial_cycle(self, loop_detector):
        """Should not detect cycle on partial pattern match."""
        for action in ["A", "B", "C", "A", "D"]:
            loop_detector.record(action)

        assert loop_detector.is_looping() is False, "Partial pattern should not trigger cycle detection"

    def test_no_false_positive_on_varied_actions(self):
        """Varied, non-repeating actions should never trigger detection."""
        detector = LoopDetector(window=50)
        for i in range(20):
            detector.record(f"action_{i}")

        assert detector.is_looping() is False, "All unique actions should not trigger detection"


class TestWindowSize:
    """Test that window size is respected."""

    def test_window_limits_history(self):
        detector = LoopDetector(window=5)
        for i in range(10):
            detector.record(f"action_{i}")

        assert len(detector.recent_actions) == 5, "History should be limited to window size"

    def test_reset_clears_history(self, loop_detector):
        loop_detector.record("test")
        loop_detector.record("test")
        loop_detector.reset()

        assert len(loop_detector.recent_actions) == 0, "Reset should clear all history"

    def test_recent_actions_tracks_recorded(self, loop_detector):
        loop_detector.record("a")
        loop_detector.record("b")
        actions = list(loop_detector.recent_actions)
        assert actions == ["a", "b"]


class TestGetPattern:
    """Test get_pattern method."""

    def test_get_pattern_returns_none_when_not_looping(self):
        detector = LoopDetector()
        detector.record("a")
        detector.record("b")
        assert detector.get_pattern() is None

    def test_get_pattern_returns_string_when_looping(self):
        detector = LoopDetector(repeat_threshold=3)
        detector.record("search")
        detector.record("search")
        detector.record("search")
        pattern = detector.get_pattern()
        assert pattern is not None
        assert isinstance(pattern, str)


class TestLoopCount:
    """Test loop_count property."""

    def test_loop_count_starts_at_zero(self):
        detector = LoopDetector()
        assert detector.loop_count == 0

    def test_loop_count_increments_on_detection(self):
        detector = LoopDetector(repeat_threshold=3)
        detector.record("x")
        detector.record("x")
        detector.record("x")
        detector.is_looping()  # triggers detection and increments count
        assert detector.loop_count >= 1
