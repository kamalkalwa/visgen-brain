from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Generator

from opentelemetry import trace
from opentelemetry.trace import StatusCode


class LLMTracer:
    """Trace LLM calls with OpenTelemetry GenAI semantic conventions.

    Uses ``gen_ai.*`` span attributes as defined by the OpenTelemetry
    Semantic Conventions for Generative AI.
    """

    def __init__(self, tracer: trace.Tracer | None = None) -> None:
        self.tracer = tracer or trace.get_tracer("visgen.brain")

    # ------------------------------------------------------------------
    # Public context managers
    # ------------------------------------------------------------------

    @contextmanager
    def trace_generate(
        self,
        model: str,
        purpose: str,
    ) -> Generator[_SpanHelper, None, None]:
        """Context manager for tracing an LLM generate call.

        Usage::

            with llm_tracer.trace_generate("gemini-2.0-flash", "planner") as span:
                response = await llm.generate(prompt)
                span.set_token_usage(response.input_tokens, response.output_tokens)

        The span automatically records latency and captures errors.
        """
        with self.tracer.start_as_current_span(
            name=f"gen_ai.generate:{purpose}",
            kind=trace.SpanKind.CLIENT,
        ) as span:
            helper = _SpanHelper(span)
            span.set_attribute("gen_ai.system", _infer_system(model))
            span.set_attribute("gen_ai.request.model", model)
            span.set_attribute("gen_ai.operation.name", "generate")
            span.set_attribute("visgen.purpose", purpose)

            start = time.perf_counter()
            try:
                yield helper
                span.set_status(StatusCode.OK)
            except Exception as exc:
                span.set_status(StatusCode.ERROR, str(exc))
                span.record_exception(exc)
                raise
            finally:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                span.set_attribute("gen_ai.latency_ms", elapsed_ms)

    @contextmanager
    def trace_generate_json(
        self,
        model: str,
        purpose: str,
        schema_name: str = "",
    ) -> Generator[_SpanHelper, None, None]:
        """Trace a structured JSON generation call.

        Behaves like :meth:`trace_generate` but adds a
        ``gen_ai.response.format`` attribute and optional schema name.
        """
        with self.tracer.start_as_current_span(
            name=f"gen_ai.generate_json:{purpose}",
            kind=trace.SpanKind.CLIENT,
        ) as span:
            helper = _SpanHelper(span)
            span.set_attribute("gen_ai.system", _infer_system(model))
            span.set_attribute("gen_ai.request.model", model)
            span.set_attribute("gen_ai.operation.name", "generate_json")
            span.set_attribute("gen_ai.response.format", "json")
            span.set_attribute("visgen.purpose", purpose)
            if schema_name:
                span.set_attribute("visgen.schema_name", schema_name)

            start = time.perf_counter()
            try:
                yield helper
                span.set_status(StatusCode.OK)
            except Exception as exc:
                span.set_status(StatusCode.ERROR, str(exc))
                span.record_exception(exc)
                raise
            finally:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                span.set_attribute("gen_ai.latency_ms", elapsed_ms)


# ------------------------------------------------------------------
# Helper exposed from context managers
# ------------------------------------------------------------------


class _SpanHelper:
    """Lightweight wrapper yielded from trace context managers.

    Callers use this to feed back token usage after the LLM responds.
    """

    def __init__(self, span: trace.Span) -> None:
        self._span = span
        self.input_tokens: int = 0
        self.output_tokens: int = 0

    def set_token_usage(self, input_tokens: int, output_tokens: int) -> None:
        """Record token counts on the active span."""
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self._span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
        self._span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
        self._span.set_attribute(
            "gen_ai.usage.total_tokens", input_tokens + output_tokens,
        )

    def set_attribute(self, key: str, value: Any) -> None:
        """Forward arbitrary attributes to the underlying span."""
        self._span.set_attribute(key, value)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------


def _infer_system(model: str) -> str:
    """Infer the gen_ai.system value from a model name."""
    model_lower = model.lower()
    if "gemini" in model_lower:
        return "google"
    if "gpt" in model_lower:
        return "openai"
    if "claude" in model_lower:
        return "anthropic"
    return "unknown"
