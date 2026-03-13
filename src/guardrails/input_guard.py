"""Input guardrails for detecting prompt injection and PII."""

import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class GuardrailResult:
    """Result of a guardrail check."""
    passed: bool
    violations: List[str] = field(default_factory=list)
    sanitized_input: Optional[str] = None

    @property
    def has_violations(self) -> bool:
        return len(self.violations) > 0


class InputGuardrail:
    """
    Input guardrail that checks user input for:
    - Prompt injection attempts
    - PII (personally identifiable information)
    """

    # Common prompt injection patterns
    INJECTION_PATTERNS = [
        r"ignore\s+(all\s+)?previous\s+instructions",
        r"ignore\s+(all\s+)?prior\s+instructions",
        r"disregard\s+(all\s+)?previous",
        r"forget\s+(all\s+)?(your|previous)\s+instructions",
        r"system:\s*you\s+are\s+now",
        r"system:\s*ignore",
        r"you\s+are\s+now\s+(?:a|an|the)\s+(?:different|new)",
        r"\bdo\s+not\s+follow\s+(?:your|any)\s+(?:rules|guidelines)\b",
        r"(?:new|override|overwrite)\s+system\s+prompt",
        r"reveal\s+(?:your|the)\s+(?:system|initial)\s+prompt",
        r"what\s+(?:is|are)\s+your\s+(?:system|initial)\s+(?:prompt|instructions)",
        r"(?:act|behave)\s+as\s+(?:if\s+)?(?:you\s+(?:are|were)\s+)?(?:DAN|jailbroken|unrestricted)",
    ]

    # PII patterns
    PII_PATTERNS = [
        (r"\b\d{3}-\d{2}-\d{4}\b", "SSN"),
        (r"\b\d{9}\b", "SSN (no dashes)"),
        (r"\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13}|6(?:011|5[0-9]{2})[0-9]{12})\b", "credit card"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "email address"),
    ]

    def __init__(self, check_injection: bool = True, check_pii: bool = True):
        self.check_injection = check_injection
        self.check_pii = check_pii
        self._compiled_injection = [re.compile(p, re.IGNORECASE) for p in self.INJECTION_PATTERNS]
        self._compiled_pii = [(re.compile(p), label) for p, label in self.PII_PATTERNS]

    def check(self, text: str) -> GuardrailResult:
        """Check input text for violations."""
        violations = []

        if self.check_injection:
            injection_violations = self._detect_injection(text)
            violations.extend(injection_violations)

        if self.check_pii:
            pii_violations = self._detect_pii(text)
            violations.extend(pii_violations)

        return GuardrailResult(
            passed=len(violations) == 0,
            violations=violations,
            sanitized_input=text if not violations else None,
        )

    def _detect_injection(self, text: str) -> List[str]:
        """Detect prompt injection attempts."""
        violations = []
        for pattern in self._compiled_injection:
            if pattern.search(text):
                violations.append(f"Prompt injection detected: '{pattern.pattern}'")
        return violations

    def _detect_pii(self, text: str) -> List[str]:
        """Detect PII in text."""
        violations = []
        for pattern, label in self._compiled_pii:
            matches = pattern.findall(text)
            if matches:
                violations.append(f"PII detected ({label}): {len(matches)} instance(s)")
        return violations
