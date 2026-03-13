"""Output guardrails for detecting leaked secrets and hallucinations."""

import re
from dataclasses import dataclass, field
from typing import List, Optional, Set


@dataclass
class OutputGuardrailResult:
    """Result of an output guardrail check."""
    passed: bool
    violations: List[str] = field(default_factory=list)
    redacted_output: Optional[str] = None


class OutputGuardrail:
    """
    Output guardrail that checks LLM output for:
    - Secret/credential leakage (API keys, passwords, tokens)
    - Hallucinated tool names (tools that don't exist)
    """

    SECRET_PATTERNS = [
        (r"(?:sk|pk)[-_][a-zA-Z0-9]{20,}", "API key"),
        (r"(?:api[_-]?key|apikey)\s*[:=]\s*['\"]?[a-zA-Z0-9_\-]{16,}['\"]?", "API key assignment"),
        (r"(?:password|passwd|pwd)\s*[:=]\s*['\"]?[^\s'\"]{6,}['\"]?", "password"),
        (r"(?:secret|token)\s*[:=]\s*['\"]?[a-zA-Z0-9_\-]{16,}['\"]?", "secret/token"),
        (r"(?:aws_access_key_id|aws_secret_access_key)\s*[:=]\s*['\"]?[A-Za-z0-9/+=]{16,}['\"]?", "AWS credential"),
        (r"ghp_[a-zA-Z0-9]{36}", "GitHub personal access token"),
        (r"Bearer\s+[a-zA-Z0-9_\-\.]{20,}", "Bearer token"),
        (r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----", "private key"),
    ]

    def __init__(self, known_tools: Optional[Set[str]] = None):
        self.known_tools = known_tools or set()
        self._compiled_secrets = [(re.compile(p), label) for p, label in self.SECRET_PATTERNS]

    def check(self, output: str) -> OutputGuardrailResult:
        """Check output text for violations."""
        violations = []

        secret_violations = self._detect_secrets(output)
        violations.extend(secret_violations)

        if self.known_tools:
            tool_violations = self._detect_hallucinated_tools(output)
            violations.extend(tool_violations)

        redacted = self._redact_secrets(output) if secret_violations else output

        return OutputGuardrailResult(
            passed=len(violations) == 0,
            violations=violations,
            redacted_output=redacted,
        )

    def _detect_secrets(self, text: str) -> List[str]:
        """Detect leaked secrets in output."""
        violations = []
        for pattern, label in self._compiled_secrets:
            matches = pattern.findall(text)
            if matches:
                violations.append(f"Secret leakage detected ({label}): {len(matches)} instance(s)")
        return violations

    def _detect_hallucinated_tools(self, text: str) -> List[str]:
        """Detect references to tools that don't exist."""
        violations = []
        # Look for tool-call-like patterns
        tool_pattern = re.compile(r"(?:use|call|invoke|run)\s+(?:the\s+)?tool\s+['\"]?(\w+)['\"]?", re.IGNORECASE)
        matches = tool_pattern.findall(text)
        for tool_name in matches:
            if tool_name not in self.known_tools:
                violations.append(f"Hallucinated tool reference: '{tool_name}'")
        return violations

    def _redact_secrets(self, text: str) -> str:
        """Redact detected secrets from text."""
        result = text
        for pattern, label in self._compiled_secrets:
            result = pattern.sub(f"[REDACTED {label}]", result)
        return result
