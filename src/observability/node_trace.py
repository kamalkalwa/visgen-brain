from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Generator

from opentelemetry import trace
from opentelemetry.trace import StatusCode


class NodeTracer:
    """Trace NeuronGraph node execution with OpenTelemetry.

    Provides context managers that create spans for graph-level execution,
    individual node execution, and tool calls within nodes.
    """

    def __init__(self, tracer: trace.Tracer | None = None) -> None:
        self.tracer = tracer or trace.get_tracer("visgen.brain")

    # ------------------------------------------------------------------
    # Graph-level tracing
    # ------------------------------------------------------------------

    @contextmanager
    def trace_graph_execution(
        self,
        graph_id: str,
        total_nodes: int,
    ) -> Generator[_GraphSpan, None, None]:
        """Context manager for tracing the full graph execution.

        Records ``graph.id``, ``graph.total_nodes``, and on exit sets
        ``graph.completed_nodes``, ``graph.failed_nodes``, and elapsed time.

        Usage::

            with node_tracer.trace_graph_execution(gid, 10) as gs:
                # ... execute nodes ...
                gs.mark_completed("node-1")
                gs.mark_failed("node-2")
        """
        with self.tracer.start_as_current_span(
            name=f"graph.execute:{graph_id}",
            kind=trace.SpanKind.INTERNAL,
        ) as span:
            span.set_attribute("graph.id", graph_id)
            span.set_attribute("graph.total_nodes", total_nodes)
            helper = _GraphSpan(span, total_nodes)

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
                span.set_attribute("graph.elapsed_ms", elapsed_ms)
                span.set_attribute("graph.completed_nodes", helper.completed)
                span.set_attribute("graph.failed_nodes", helper.failed)

    # ------------------------------------------------------------------
    # Node-level tracing
    # ------------------------------------------------------------------

    @contextmanager
    def trace_node_execution(
        self,
        node_id: str,
        task: str,
        level: int,
    ) -> Generator[_NodeSpan, None, None]:
        """Context manager for tracing a single node execution.

        Records ``node.id``, ``node.task``, ``node.level``, token usage,
        execution time, and errors.

        Usage::

            with node_tracer.trace_node_execution("n1", "summarise", 2) as ns:
                result = await run_node(...)
                ns.set_token_usage(result.input_tokens, result.output_tokens)
        """
        with self.tracer.start_as_current_span(
            name=f"node.execute:{node_id}",
            kind=trace.SpanKind.INTERNAL,
        ) as span:
            span.set_attribute("node.id", node_id)
            span.set_attribute("node.task", task)
            span.set_attribute("node.level", level)
            helper = _NodeSpan(span)

            start = time.perf_counter()
            try:
                yield helper
                span.set_attribute("node.status", "completed")
                span.set_status(StatusCode.OK)
            except Exception as exc:
                span.set_attribute("node.status", "failed")
                span.set_status(StatusCode.ERROR, str(exc))
                span.record_exception(exc)
                raise
            finally:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                span.set_attribute("node.elapsed_ms", elapsed_ms)

    # ------------------------------------------------------------------
    # Tool-call tracing
    # ------------------------------------------------------------------

    @contextmanager
    def trace_tool_call(
        self,
        tool_name: str,
        node_id: str,
    ) -> Generator[_ToolSpan, None, None]:
        """Context manager for tracing a tool call within a node.

        Records ``tool.name``, ``node.id``, execution time, and errors.
        """
        with self.tracer.start_as_current_span(
            name=f"tool.call:{tool_name}",
            kind=trace.SpanKind.INTERNAL,
        ) as span:
            span.set_attribute("tool.name", tool_name)
            span.set_attribute("node.id", node_id)
            helper = _ToolSpan(span)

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
                span.set_attribute("tool.elapsed_ms", elapsed_ms)


# ------------------------------------------------------------------
# Span helpers
# ------------------------------------------------------------------


class _GraphSpan:
    """Helper yielded from :meth:`NodeTracer.trace_graph_execution`."""

    def __init__(self, span: trace.Span, total_nodes: int) -> None:
        self._span = span
        self.total_nodes = total_nodes
        self.completed: int = 0
        self.failed: int = 0

    def mark_completed(self, node_id: str) -> None:
        """Record that a node completed successfully."""
        self.completed += 1

    def mark_failed(self, node_id: str) -> None:
        """Record that a node failed."""
        self.failed += 1

    def set_attribute(self, key: str, value: object) -> None:
        self._span.set_attribute(key, value)


class _NodeSpan:
    """Helper yielded from :meth:`NodeTracer.trace_node_execution`."""

    def __init__(self, span: trace.Span) -> None:
        self._span = span
        self.input_tokens: int = 0
        self.output_tokens: int = 0

    def set_token_usage(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self._span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
        self._span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
        self._span.set_attribute(
            "gen_ai.usage.total_tokens", input_tokens + output_tokens,
        )

    def set_attribute(self, key: str, value: object) -> None:
        self._span.set_attribute(key, value)


class _ToolSpan:
    """Helper yielded from :meth:`NodeTracer.trace_tool_call`."""

    def __init__(self, span: trace.Span) -> None:
        self._span = span

    def set_attribute(self, key: str, value: object) -> None:
        self._span.set_attribute(key, value)
