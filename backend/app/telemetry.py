"""
OpenTelemetry configuration for comprehensive performance monitoring
Traces requests from Next.js → FastAPI → Sixtyfour API
"""

import os
import time
import logging
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager

from opentelemetry import trace, baggage, context
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.aiohttp_client import AioHttpClientInstrumentor
from opentelemetry.instrumentation.asyncio import AsyncioInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.celery import CeleryInstrumentor
from opentelemetry.propagate import set_global_textmap
from opentelemetry.propagators.b3 import B3MultiFormat
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION, DEPLOYMENT_ENVIRONMENT

logger = logging.getLogger(__name__)

class TelemetryConfig:
    """Centralized telemetry configuration"""
    
    def __init__(self):
        self.service_name = os.getenv("OTEL_SERVICE_NAME", "sixtyfour-backend")
        self.service_version = os.getenv("OTEL_SERVICE_VERSION", "1.0.0")
        self.environment = os.getenv("OTEL_ENVIRONMENT", "development")
        self.otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
        self.enable_telemetry = os.getenv("OTEL_ENABLED", "true").lower() == "true"
        
        self.tracer_provider = None
        self.tracer = None
        
    def setup_telemetry(self):
        """Initialize OpenTelemetry with all instrumentations"""
        if not self.enable_telemetry:
            logger.info("OpenTelemetry is disabled")
            return
            
        try:
            # Create resource with service metadata
            resource = Resource(attributes={
                SERVICE_NAME: self.service_name,
                SERVICE_VERSION: self.service_version,
                DEPLOYMENT_ENVIRONMENT: self.environment,
                "service.instance.id": os.getenv("HOSTNAME", "local"),
            })
            
            # Set up tracer provider
            self.tracer_provider = TracerProvider(resource=resource)
            
            # Set up OTLP exporter (for Grafana Tempo, Jaeger, etc.)
            otlp_exporter = OTLPSpanExporter(
                endpoint=self.otlp_endpoint,
                insecure=self.otlp_endpoint.startswith("http://")
            )
            
            # Add batch span processor
            span_processor = BatchSpanProcessor(otlp_exporter)
            self.tracer_provider.add_span_processor(span_processor)
            
            # Set global tracer provider
            trace.set_tracer_provider(self.tracer_provider)
            
            # Set up B3 propagation for compatibility with frontend
            set_global_textmap(B3MultiFormat())
            
            # Get tracer for manual instrumentation
            self.tracer = trace.get_tracer(__name__)
            
            # Instrument all the things
            self._setup_instrumentations()
            
            logger.info(f"OpenTelemetry initialized for {self.service_name}")
            
        except Exception as e:
            logger.error(f"Failed to initialize OpenTelemetry: {e}")
            self.enable_telemetry = False
    
    def _setup_instrumentations(self):
        """Set up all instrumentations"""
        # FastAPI instrumentation
        FastAPIInstrumentor.instrument(
            tracer_provider=self.tracer_provider,
            excluded_urls="/health,/metrics"
        )
        
        # aioHTTP client instrumentation (for Sixtyfour API calls)
        AioHttpClientInstrumentor.instrument(
            tracer_provider=self.tracer_provider,
            span_callback=self._aiohttp_span_callback
        )
        
        # Asyncio instrumentation
        AsyncioInstrumentor.instrument(tracer_provider=self.tracer_provider)
        
        # Logging instrumentation
        LoggingInstrumentor.instrument(
            tracer_provider=self.tracer_provider,
            set_logging_format=True,
            log_level=logging.INFO
        )
        
        # SQLAlchemy instrumentation
        try:
            from app.database import engine
            SQLAlchemyInstrumentor.instrument(engine=engine, tracer_provider=self.tracer_provider)
        except Exception as e:
            logger.warning(f"Failed to instrument SQLAlchemy: {e}")
        
        # Celery instrumentation
        try:
            CeleryInstrumentor.instrument(tracer_provider=self.tracer_provider)
        except Exception as e:
            logger.warning(f"Failed to instrument Celery: {e}")
    
    def _aiohttp_span_callback(self, span, request):
        """Custom callback for aioHTTP spans to add Sixtyfour API context"""
        if "sixtyfour" in request.url.lower():
            span.set_attribute("http.service", "sixtyfour-api")
            span.set_attribute("service.type", "external-api")
    
    def create_span(self, name: str, kind: trace.SpanKind = trace.SpanKind.INTERNAL):
        """Create a new span with proper naming"""
        if not self.tracer:
            return trace.NoopSpan()
        return self.tracer.start_span(name, kind=kind)
    
    @asynccontextmanager
    async def trace_async(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """Async context manager for tracing operations"""
        if not self.tracer:
            yield
            return
            
        with self.tracer.start_as_current_span(name) as span:
            if attributes:
                for key, value in attributes.items():
                    span.set_attribute(key, str(value))
            
            # Add timing
            start_time = time.perf_counter_ns()
            try:
                yield span
            finally:
                duration_ns = time.perf_counter_ns() - start_time
                span.set_attribute("duration_ns", duration_ns)
                span.set_attribute("duration_ms", duration_ns / 1_000_000)
    
    def add_traceparent_to_headers(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Add traceparent header to outgoing requests"""
        if not self.enable_telemetry:
            return headers
            
        span = trace.get_current_span()
        if span:
            span_context = span.get_span_context()
            if span_context.is_valid:
                # Convert to traceparent format: version-trace-id-span-id-flags
                trace_id = format(span_context.trace_id, '032x')
                span_id = format(span_context.span_id, '016x')
                trace_flags = format(span_context.trace_flags, '02x')
                traceparent = f"00-{trace_id}-{span_id}-{trace_flags}"
                
                headers = headers.copy()
                headers['traceparent'] = traceparent
                headers['tracestate'] = ''
        
        return headers
    
    def log_performance(self, operation: str, duration_us: float, 
                       sixtyfour_duration_ms: Optional[float] = None,
                       additional_attrs: Optional[Dict[str, Any]] = None):
        """Log structured performance data with trace context"""
        span = trace.get_current_span()
        
        log_data = {
            "operation": operation,
            "duration_us": duration_us,
            "duration_ms": duration_us / 1000,
            "trace_id": span.get_span_context().trace_id if span else None,
            "span_id": span.get_span_context().span_id if span else None,
        }
        
        if sixtyfour_duration_ms:
            log_data["sixtyfour_api_ms"] = sixtyfour_duration_ms
            log_data["code_vs_api_ratio"] = (duration_us / 1000) / sixtyfour_duration_ms if sixtyfour_duration_ms > 0 else None
        
        if additional_attrs:
            log_data.update(additional_attrs)
        
        # Add to span attributes
        if span:
            for key, value in log_data.items():
                span.set_attribute(f"perf.{key}", str(value))
        
        # Log as JSON
        logger.info(f"Performance: {log_data}")
    
    def shutdown(self):
        """Clean shutdown of telemetry"""
        if self.tracer_provider:
            self.tracer_provider.shutdown()

# Global telemetry instance
telemetry = TelemetryConfig()
