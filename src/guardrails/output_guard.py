"""Output guardrails — validate LLM outputs before execution or delivery.

Checks LLM responses for:
1. Hallucinated tool calls (tools that don't exist)
2. PII leakage in responses
3. Policy violations
4. Malformed structured outputs
"""
import re
import json
import logging
from typing import Any, Dict, List, Optional, Set
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class OutputGuardrail:
    """Validates LLM outputs before they are executed or returned to user.

    Usage:
        guard = OutputGuardrail(valid_tools={"file", "browser", "code"})

        # Check text output
        result = guard.check_text("Here is the result...")

        # Check tool call
        result = guard.check_tool_call("database", "drop", {"table": "users"})

        # Check JSON output
        result = guard.check_json_output('{"key": "value"}', required_keys=["key"])
    """

    def __init__(self, valid_tools: Optional[Set[str]] = None,
                 max_output_length: int = 100000,
                 blocked_output_patterns: Optional[List[str]] = None):
        self.valid_tools = valid_tools or set()
        self.max_output_length = max_output_length
        self.blocked_output_patterns = blocked_output_patterns or []

        # Patterns that should never appear in outputs
        self._sensitive_patterns = [
            r"sk-[a-zA-Z0-9]{20,}",          # OpenAI API keys
            r"AKIA[0-9A-Z]{16}",              # AWS access keys
            r"ghp_[a-zA-Z0-9]{36}",           # GitHub tokens
            r"-----BEGIN\s+(RSA\s+)?PRIVATE\s+KEY-----",  # Private keys
            r"password\s*[=:]\s*['\"][^'\"]+['\"]",       # Hardcoded passwords
        ]

    def check_text(self, text: str) -> "GuardrailResult":
        """Check text output for policy violations."""
        from src.guardrails.input_guard import GuardrailResult

        if len(text) > self.max_output_length:
            return GuardrailResult(
                passed=False, blocked=True,
                guardrail_name="output_length",
                reason=f"Output exceeds max length: {len(text)}",
                severity="warning",
            )

        # Check for leaked secrets
        for pattern in self._sensitive_patterns:
            if re.search(pattern, text):
                return GuardrailResult(
                    passed=False, blocked=True,
                    guardrail_name="secret_leakage",
                    reason=f"Potential secret/credential detected in output",
                    severity="critical",
                )

        # Check custom blocked patterns
        for pattern in self.blocked_output_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return GuardrailResult(
                    passed=False, blocked=True,
                    guardrail_name="blocked_output_pattern",
                    reason=f"Output matches blocked pattern",
                    severity="warning",
                )

        return GuardrailResult(passed=True, guardrail_name="output_text")

    def check_tool_call(self, tool: str, action: str,
                        params: Dict[str, Any]) -> "GuardrailResult":
        """Check if a tool call is valid."""
        from src.guardrails.input_guard import GuardrailResult

        # Check if tool exists
        if self.valid_tools and tool not in self.valid_tools:
            return GuardrailResult(
                passed=False, blocked=True,
                guardrail_name="invalid_tool",
                reason=f"Tool '{tool}' is not in the valid tools list: {self.valid_tools}",
                severity="critical",
            )

        # Check for suspicious parameter values
        for key, value in params.items():
            if isinstance(value, str):
                for pattern in self._sensitive_patterns:
                    if re.search(pattern, value):
                        return GuardrailResult(
                            passed=False, blocked=True,
                            guardrail_name="sensitive_param",
                            reason=f"Sensitive data in parameter '{key}'",
                            severity="critical",
                        )

        return GuardrailResult(passed=True, guardrail_name="tool_call")

    def check_json_output(self, text: str,
                          required_keys: Optional[List[str]] = None) -> "GuardrailResult":
        """Validate JSON output structure."""
        from src.guardrails.input_guard import GuardrailResult

        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            return GuardrailResult(
                passed=False, blocked=True,
                guardrail_name="json_validation",
                reason=f"Invalid JSON output: {e}",
                severity="warning",
            )

        if required_keys:
            missing = [k for k in required_keys if k not in data]
            if missing:
                return GuardrailResult(
                    passed=False, blocked=True,
                    guardrail_name="json_schema",
                    reason=f"Missing required keys: {missing}",
                    severity="warning",
                )

        return GuardrailResult(passed=True, guardrail_name="json_output")

    def add_valid_tool(self, tool_name: str):
        """Register a valid tool name."""
        self.valid_tools.add(tool_name)

    def add_blocked_pattern(self, pattern: str):
        """Add a blocked output pattern."""
        self.blocked_output_patterns.append(pattern)
