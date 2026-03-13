from __future__ import annotations

from pydantic import BaseModel
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased


class TracingConfig(BaseModel):
    """Configuration for OpenTelemetry tracing."""

    service_name: str = "visgen-brain"
    exporter: str = "console"  # "console", "jaeger", "otlp"
    endpoint: str = ""
    sample_rate: float = 1.0


def setup_tracing(config: TracingConfig | None = None) -> trace.Tracer:
    """Initialize OpenTelemetry tracing with configured exporter.

    Args:
        config: Tracing configuration. Uses defaults if not provided.

    Returns:
        A configured OpenTelemetry Tracer instance.
    """
    config = config or TracingConfig()

    resource = Resource.create({
        "service.name": config.service_name,
        "service.version": "1.0.0",
    })

    sampler = TraceIdRatioBased(config.sample_rate)
    provider = TracerProvider(resource=resource, sampler=sampler)

    if config.exporter == "console":
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    elif config.exporter == "otlp":
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
            OTLPSpanExporter,
        )

        exporter = OTLPSpanExporter(
            endpoint=config.endpoint or "http://localhost:4317",
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
    elif config.exporter == "jaeger":
        from opentelemetry.exporter.jaeger.thrift import JaegerExporter

        exporter = JaegerExporter(
            agent_host_name=config.endpoint or "localhost",
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
    else:
        raise ValueError(f"Unsupported exporter: {config.exporter!r}")

    trace.set_tracer_provider(provider)
    return trace.get_tracer("visgen.brain")


# Module-level tracer — uses whatever provider is currently set
# (NoOp by default until setup_tracing is called).
tracer = trace.get_tracer("visgen.brain")
