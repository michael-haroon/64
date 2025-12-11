import logging
import os
from typing import Dict, Any
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource

logger = logging.getLogger(__name__)

# Import at the end to avoid circular imports
perf_monitor = None

class TelemetryManager:
    def __init__(self):
        self._initialized = False
        self._tracer = None
        
    def initialize(self, service_name: str = "sixtyfour-backend", otlp_endpoint: str = os.getenv("JAEGER_ENDPOINT", "http://jaeger:4317")):
        """Initialize OpenTelemetry tracing"""
        if self._initialized:
            return
            
        try:
            # Create a resource with service information
            resource = Resource.create({
                "service.name": service_name,
                "service.version": "1.0.0"
            })
            
            # Set up the tracer provider
            trace.set_tracer_provider(TracerProvider(resource=resource))
            tracer_provider = trace.get_tracer_provider()
            
            # Set up OTLP exporter (for Jaeger)
            otlp_exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
            span_processor = BatchSpanProcessor(otlp_exporter)
            tracer_provider.add_span_processor(span_processor)
            
            self._tracer = trace.get_tracer(__name__)
            self._initialized = True
            
            logger.info(f"Telemetry initialized for {service_name}")
            
        except Exception as e:
            logger.warning(f"Failed to initialize telemetry: {e}")
            self._tracer = trace.get_tracer(__name__)  # Fallback tracer
    
    def get_tracer(self):
        """Get the tracer instance"""
        if not self._initialized:
            self.initialize()
        return self._tracer or trace.get_tracer(__name__)
    
    def create_span(self, name: str, **kwargs):
        """Create a new span"""
        tracer = self.get_tracer()
        return tracer.start_as_current_span(name, **kwargs)
    
    def trace_async(self, name: str, attributes: Dict[str, Any] = None):
        """Context manager for async tracing"""
        from contextlib import asynccontextmanager
        
        @asynccontextmanager
        async def tracer_context():
            tracer = self.get_tracer()
            span = tracer.start_span(name)
            try:
                if attributes:
                    for key, value in attributes.items():
                        span.set_attribute(key, value)
                with trace.use_span(span, True):
                    yield span
            finally:
                span.end()
        
        return tracer_context()
    
    def log_performance(self, operation: str, duration_ms: float = None, duration_us: float = None, metadata: Dict[str, Any] = None, additional_attrs: Dict[str, Any] = None, **kwargs):
        """Log performance metrics"""
        # Handle both duration_ms and duration_us
        if duration_us is not None:
            duration_ms = duration_us / 1000  # Convert microseconds to milliseconds
        elif duration_ms is None:
            raise ValueError("Either duration_ms or duration_us must be provided")
            
        logger.info(f"Performance: {operation} took {duration_ms:.2f}ms")
        
        # Merge all metadata
        all_metadata = metadata or {}
        if additional_attrs:
            all_metadata.update(additional_attrs)
        if kwargs:
            all_metadata.update(kwargs)
            
        if all_metadata:
            logger.debug(f"Metadata: {all_metadata}")
        
        # Also add to performance monitor for compatibility
        try:
            from .performance_monitor import perf_monitor
            if hasattr(perf_monitor, 'timings'):
                perf_monitor.timings.setdefault(operation, []).append(duration_ms)
        except ImportError:
            pass
    
    def add_traceparent_to_headers(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Add traceparent header to HTTP headers for distributed tracing"""
        try:
            # Get current span context
            current_span = trace.get_current_span()
            if current_span and current_span.is_recording():
                # Get trace context
                span_context = current_span.get_span_context()
                if span_context.is_valid:
                    # Create traceparent header
                    trace_id = format(span_context.trace_id, '032x')
                    span_id = format(span_context.span_id, '016x')
                    trace_flags = format(span_context.trace_flags, '02x')
                    traceparent = f"00-{trace_id}-{span_id}-{trace_flags}"
                    
                    # Add to headers
                    headers_with_trace = headers.copy()
                    headers_with_trace['traceparent'] = traceparent
                    return headers_with_trace
            
            # Return original headers if no active span
            return headers.copy()
            
        except Exception as e:
            logger.warning(f"Failed to add traceparent header: {e}")
            return headers.copy()

telemetry = TelemetryManager()
