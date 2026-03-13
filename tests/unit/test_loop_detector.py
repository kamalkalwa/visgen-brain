"""Tests for LoopDetector action pattern detection."""

import pytest
from src.resilience.loop_detector import LoopDetector


class TestExactRepeatDetection:
    """Test detection of exact repeated actions."""

    def test_detects_exact_repeat(self, loop_detector):
        """Should detect when the same action is repeated N times."""
        loop_detector.record_action("search")
        loop_detector.record_action("search")
        result = loop_detector.record_action("search")

        assert result is not None, "Should detect exact repeat after threshold"
        loop_type, pattern = result
        assert loop_type == "exact_repeat"
        assert pattern == ["search"]

    def test_no_detection_below_threshold(self, loop_detector):
        """Should not detect repeat below threshold."""
        result1 = loop_detector.record_action("search")
        result2 = loop_detector.record_action("search")

        assert result1 is None
        assert result2 is None

    def test_different_actions_no_repeat(self, loop_detector):
        """Should not flag different sequential actions as repeats."""
        results = []
        for action in ["search", "read", "write", "search", "read"]:
            results.append(loop_detector.record_action(action))

        assert all(r is None for r in results), "Varied actions should not trigger repeat detection"


class TestCycleDetection:
    """Test detection of repeating cycles."""

    def test_detects_two_element_cycle(self, loop_detector):
        """Should detect A->B->A->B pattern."""
        loop_detector.record_action("A")
        loop_detector.record_action("B")
        loop_detector.record_action("A")
        result = loop_detector.record_action("B")

        assert result is not None, "Should detect A->B->A->B cycle"
        loop_type, pattern = result
        assert loop_type == "cycle"
        assert pattern == ["A", "B"]

    def test_detects_three_element_cycle(self, loop_detector):
        """Should detect A->B->C->A->B->C pattern."""
        for action in ["A", "B", "C", "A", "B"]:
            loop_detector.record_action(action)
        result = loop_detector.record_action("C")

        assert result is not None, "Should detect A->B->C cycle"
        loop_type, pattern = result
        assert loop_type == "cycle"
        assert len(pattern) == 3

    def test_no_false_positive_on_partial_cycle(self, loop_detector):
        """Should not detect cycle on partial pattern match."""
        results = []
        for action in ["A", "B", "C", "A", "D"]:
            results.append(loop_detector.record_action(action))

        assert all(r is None for r in results), "Partial pattern should not trigger cycle detection"

    def test_no_false_positive_on_varied_actions(self):
        """Varied, non-repeating actions should never trigger detection."""
        detector = LoopDetector(window_size=50)
        results = []
        for i in range(20):
            results.append(detector.record_action(f"action_{i}"))

        assert all(r is None for r in results), "All unique actions should not trigger detection"


class TestWindowSize:
    """Test that window size is respected."""

    def test_window_limits_history(self):
        detector = LoopDetector(window_size=5)
        for i in range(10):
            detector.record_action(f"action_{i}")

        assert len(detector.history) == 5, "History should be limited to window_size"

    def test_reset_clears_history(self, loop_detector):
        loop_detector.record_action("test")
        loop_detector.record_action("test")
        loop_detector.reset()

        assert len(loop_detector.history) == 0, "Reset should clear all history"

    def test_history_property_returns_list(self, loop_detector):
        loop_detector.record_action("a")
        loop_detector.record_action("b")
        history = loop_detector.history
        assert history == ["a", "b"]
