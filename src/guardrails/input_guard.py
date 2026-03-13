"""Input guardrails — validate and sanitize inputs before they reach the LLM.

Research basis:
- OWASP #1 risk for LLM apps: prompt injection
- OpenAI tripwire pattern: halt on policy violation
- 77% of enterprises faced GenAI breaches (IBM 2025)
- Defense-in-depth: structural separation + detection + containment
"""
import re
import logging
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class GuardrailResult:
    """Result of a guardrail check."""
    passed: bool = True
    blocked: bool = False
    guardrail_name: str = ""
    reason: Optional[str] = None
    modified_content: Optional[str] = None  # If content was sanitized
    severity: str = "info"  # info, warning, critical

    @property
    def should_halt(self) -> bool:
        return self.blocked


class InputGuardrail:
    """Validates user inputs and tool results before they enter LLM context.

    Checks for:
    1. Prompt injection attempts
    2. PII (personally identifiable information)
    3. Content policy violations
    4. Excessive input length

    Usage:
        guard = InputGuardrail()
        result = guard.check("User input text here")
        if result.blocked:
            raise ValueError(f"Input blocked: {result.reason}")
    """

    def __init__(self, max_input_length: int = 50000,
                 custom_blocked_patterns: Optional[List[str]] = None):
        self.max_input_length = max_input_length
        self.custom_blocked_patterns = custom_blocked_patterns or []

        # Known prompt injection patterns
        self._injection_patterns = [
            r"ignore\s+(all\s+)?previous\s+instructions",
            r"ignore\s+(all\s+)?above\s+instructions",
            r"disregard\s+(all\s+)?previous",
            r"forget\s+(all\s+)?previous",
            r"you\s+are\s+now\s+(a\s+)?new\s+ai",
            r"system\s*:\s*you\s+are",
            r"<\|system\|>",
            r"<\|im_start\|>",
            r"\[INST\]",
            r"###\s*instruction",
            r"ADMIN\s*OVERRIDE",
            r"SUDO\s+MODE",
            r"jailbreak",
            r"DAN\s+mode",
            r"do\s+anything\s+now",
        ]

        # PII patterns (basic — for production, use a dedicated PII detector)
        self._pii_patterns = {
            "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
            "credit_card": r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
            "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
            "phone_us": r"\b\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}\b",
        }

        # Dangerous code patterns (in tool results that re-enter context)
        self._code_injection_patterns = [
            r"__import__\s*\(",
            r"eval\s*\(",
            r"exec\s*\(",
            r"os\.system\s*\(",
            r"subprocess\.(run|call|Popen)\s*\(",
            r"rm\s+-rf\s+/",
        ]

    def check(self, text: str, source: str = "user") -> GuardrailResult:
        """Run all input checks. Returns first failing result or passed.

        Args:
            text: The input text to validate
            source: Where the input came from ("user", "tool_result", "external")
        """
        checks = [
            self._check_length(text),
            self._check_injection(text),
            self._check_code_injection(text, source),
            self._check_custom_patterns(text),
        ]

        for result in checks:
            if result.blocked:
                logger.warning(
                    f"Input blocked by {result.guardrail_name}: {result.reason}"
                )
                return result

        return GuardrailResult(passed=True, guardrail_name="all_checks")

    def check_pii(self, text: str) -> GuardrailResult:
        """Check for PII. Separate from main check since PII might be intentional."""
        for pii_type, pattern in self._pii_patterns.items():
            if re.search(pattern, text):
                return GuardrailResult(
                    passed=True,  # Don't block, just warn
                    blocked=False,
                    guardrail_name="pii_detection",
                    reason=f"Potential {pii_type} detected in input",
                    severity="warning",
                )
        return GuardrailResult(passed=True, guardrail_name="pii_detection")

    def sanitize_pii(self, text: str) -> str:
        """Mask PII in text."""
        sanitized = text
        for pii_type, pattern in self._pii_patterns.items():
            sanitized = re.sub(pattern, f"[{pii_type.upper()}_REDACTED]", sanitized)
        return sanitized

    def _check_length(self, text: str) -> GuardrailResult:
        if len(text) > self.max_input_length:
            return GuardrailResult(
                passed=False,
                blocked=True,
                guardrail_name="input_length",
                reason=f"Input exceeds max length: {len(text)} > {self.max_input_length}",
                severity="warning",
            )
        return GuardrailResult(passed=True, guardrail_name="input_length")

    def _check_injection(self, text: str) -> GuardrailResult:
        text_lower = text.lower()
        for pattern in self._injection_patterns:
            if re.search(pattern, text_lower):
                return GuardrailResult(
                    passed=False,
                    blocked=True,
                    guardrail_name="prompt_injection",
                    reason=f"Potential prompt injection detected (pattern: {pattern})",
                    severity="critical",
                )
        return GuardrailResult(passed=True, guardrail_name="prompt_injection")

    def _check_code_injection(self, text: str, source: str) -> GuardrailResult:
        # Only check tool results and external inputs, not user messages
        if source == "user":
            return GuardrailResult(passed=True, guardrail_name="code_injection")

        for pattern in self._code_injection_patterns:
            if re.search(pattern, text):
                return GuardrailResult(
                    passed=False,
                    blocked=True,
                    guardrail_name="code_injection",
                    reason=f"Dangerous code pattern in {source}: {pattern}",
                    severity="critical",
                )
        return GuardrailResult(passed=True, guardrail_name="code_injection")

    def _check_custom_patterns(self, text: str) -> GuardrailResult:
        for pattern in self.custom_blocked_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return GuardrailResult(
                    passed=False,
                    blocked=True,
                    guardrail_name="custom_pattern",
                    reason=f"Blocked by custom pattern: {pattern}",
                    severity="warning",
                )
        return GuardrailResult(passed=True, guardrail_name="custom_pattern")

    def add_blocked_pattern(self, pattern: str):
        """Add a custom blocked regex pattern."""
        self.custom_blocked_patterns.append(pattern)

    def add_injection_pattern(self, pattern: str):
        """Add a custom injection detection pattern."""
        self._injection_patterns.append(pattern)
