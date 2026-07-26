"""
OpenTelemetry tracing setup.

Uses OTLP/gRPC export unconditionally rather than branching on whether a
collector is reachable: BatchSpanProcessor exports asynchronously and
swallows connection failures, so running without a collector (e.g. local
dev without the observability docker-compose profile up) just means spans
are generated and silently dropped — never a startup failure or a blocked
request. FastAPI auto-instrumentation gives every HTTP request a span for
free; provider-call spans are added around the one place that matters
(RoutingService) in a later pass once a collector is actually wired into
docker-compose.
"""

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.config.settings import Settings

# The global TracerProvider can only be meaningfully configured once per
# process; create_app() is called repeatedly in tests (a fresh app per
# test), so this guard keeps that idempotent instead of stacking a new
# BatchSpanProcessor/exporter pair onto the global provider every time.
_tracing_configured = False


def configure_tracing(app: FastAPI, settings: Settings) -> None:
    global _tracing_configured

    if not _tracing_configured:
        provider = TracerProvider(resource=Resource.create({SERVICE_NAME: settings.app_name}))
        exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint, insecure=True)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        _tracing_configured = True

    FastAPIInstrumentor.instrument_app(app)
