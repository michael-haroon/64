/**
 * OpenTelemetry configuration for Next.js frontend
 * Traces user interactions, React renders, and API calls
 */

import {
  trace,
  context,
  propagation,
  SpanKind,
  SpanStatusCode,
} from '@opentelemetry/api';
import {
  WebTracerProvider,
  BatchSpanProcessor,
} from '@opentelemetry/sdk-trace-web';
import { OTLPTraceExporter } from '@opentelemetry/exporter-otlp-http';
import { B3Propagator } from '@opentelemetry/propagator-b3';
import { ZoneContextManager } from '@opentelemetry/context-zone';
import { FetchInstrumentation } from '@opentelemetry/instrumentation-fetch';
import { XMLHttpRequestInstrumentation } from '@opentelemetry/instrumentation-xml-http-request';

export class FrontendTelemetry {
  private tracerProvider: WebTracerProvider | null = null;
  private tracer: trace.Tracer | null = null;
  private enabled: boolean;

  constructor() {
    this.enabled = process.env.NEXT_PUBLIC_OTEL_ENABLED !== 'false';
  }

  initialize() {
    if (!this.enabled || typeof window === 'undefined') {
      console.log('OpenTelemetry disabled or not in browser environment');
      return;
    }

    try {
      // Set up propagator for B3 format (compatible with backend)
      propagation.setGlobalPropagator(new B3Propagator());

      // Set up context manager for React/Next.js
      const contextManager = new ZoneContextManager();
      context.setGlobalContextManager(contextManager);

      // Create tracer provider
      this.tracerProvider = new WebTracerProvider({
        resource: {
          serviceName: process.env.NEXT_PUBLIC_OTEL_SERVICE_NAME || 'sixtyfour-frontend',
          serviceVersion: process.env.NEXT_PUBLIC_OTEL_SERVICE_VERSION || '1.0.0',
          environment: process.env.NEXT_PUBLIC_OTEL_ENVIRONMENT || 'development',
        },
      });

      // Set up OTLP exporter
      const exporter = new OTLPTraceExporter({
        url: process.env.NEXT_PUBLIC_OTEL_EXPORTER_OTLP_ENDPOINT || 'http://localhost:4318/v1/traces',
        headers: {},
      });

      // Add batch span processor
      const spanProcessor = new BatchSpanProcessor(exporter);
      this.tracerProvider.addSpanProcessor(spanProcessor);

      // Register the provider
      this.tracerProvider.register({
        contextManager,
      });

      // Get tracer for manual instrumentation
      this.tracer = trace.getTracer('frontend-telemetry');

      // Set up instrumentations
      this.setupInstrumentations();

      console.log('Frontend OpenTelemetry initialized');
    } catch (error) {
      console.error('Failed to initialize frontend OpenTelemetry:', error);
      this.enabled = false;
    }
  }

  private setupInstrumentations() {
    if (!this.tracerProvider) return;

    // Fetch instrumentation (for API calls)
    const fetchInstrumentation = new FetchInstrumentation({
      propagateTraceHeaderCorsUrls: [
        /.*/g, // Match all URLs for comprehensive tracing
      ],
      clearTimingResources: true,
      spanNameBuilder: (url, method) => {
        const urlObj = new URL(url);
        return `${method} ${urlObj.pathname}`;
      },
    });

    // XMLHttpRequest instrumentation (fallback)
    const xhrInstrumentation = new XMLHttpRequestInstrumentation({
      propagateTraceHeaderCorsUrls: [/.*/g],
    });

    // Register instrumentations
    this.tracerProvider.addSpanProcessor(fetchInstrumentation);
    this.tracerProvider.addSpanProcessor(xhrInstrumentation);
  }

  createSpan(name: string, kind: SpanKind = SpanKind.INTERNAL) {
    if (!this.tracer) {
      return trace.getTracer('noop').startSpan(name, { kind });
    }
    return this.tracer.startSpan(name, { kind });
  }

  traceAsync<T>(
    name: string,
    fn: (span: trace.Span) => Promise<T>,
    attributes?: Record<string, string | number>,
    kind: SpanKind = SpanKind.INTERNAL
  ): Promise<T> {
    if (!this.tracer) {
      return fn(trace.getTracer('noop').startSpan(name, { kind }));
    }

    return this.tracer.startActiveSpan(name, { kind, attributes }, async (span) => {
      try {
        const result = await fn(span);
        span.setStatus({ code: SpanStatusCode.OK });
        return result;
      } catch (error) {
        span.setStatus({
          code: SpanStatusCode.ERROR,
          message: error instanceof Error ? error.message : 'Unknown error',
        });
        span.recordException(error instanceof Error ? error : new Error(String(error)));
        throw error;
      } finally {
        span.end();
      }
    });
  }

  // Add traceparent header to outgoing requests
  addTraceparentToHeaders(headers: Record<string, string>): Record<string, string> {
    if (!this.enabled) return headers;

    const activeSpan = trace.getSpan(context.active());
    if (activeSpan) {
      const spanContext = activeSpan.spanContext();
      if (spanContext.traceFlags) {
        const traceId = spanContext.traceId;
        const spanId = spanContext.spanId;
        const traceFlags = '01'; // SAMPLED
        const traceparent = `00-${traceId}-${spanId}-${traceFlags}`;

        return {
          ...headers,
          traceparent,
        };
      }
    }

    return headers;
  }

  // Log performance with trace context
  logPerformance(operation: string, durationMs: number, additionalAttrs?: Record<string, any>) {
    const activeSpan = trace.getSpan(context.active());
    
    const logData = {
      operation,
      duration_ms: durationMs,
      duration_us: durationMs * 1000,
      timestamp: Date.now(),
      ...additionalAttrs,
    };

    // Add to span attributes
    if (activeSpan) {
      Object.entries(logData).forEach(([key, value]) => {
        activeSpan.setAttribute(`perf.${key}`, String(value));
      });
    }

    // Log to console in development
    if (process.env.NODE_ENV === 'development') {
      console.log(`Performance: ${JSON.stringify(logData)}`);
    }
  }

  // React component performance tracking
  trackComponentRender(componentName: string, renderTimeMs: number) {
    this.logPerformance(`react_render_${componentName}`, renderTimeMs, {
      component: componentName,
      type: 'react_render',
    });
  }

  // User interaction tracking
  trackUserInteraction(interactionType: string, element: string, durationMs?: number) {
    const span = this.createSpan(`user.${interactionType}`, SpanKind.CLIENT);
    span.setAttribute('user.interaction.type', interactionType);
    span.setAttribute('user.interaction.element', element);
    
    if (durationMs) {
      span.setAttribute('user.interaction.duration_ms', durationMs);
    }

    span.end();
  }

  // API call tracking
  trackApiCall(url: string, method: string, statusCode: number, durationMs: number) {
    this.logPerformance(`api_${method.toLowerCase()}`, durationMs, {
      url,
      method,
      status_code: statusCode,
      type: 'api_call',
    });
  }

  shutdown() {
    if (this.tracerProvider) {
      this.tracerProvider.shutdown();
    }
  }
}

// Global telemetry instance
export const frontendTelemetry = new FrontendTelemetry();

// Initialize on client side
if (typeof window !== 'undefined') {
  // Initialize after a short delay to ensure page is loaded
  setTimeout(() => {
    frontendTelemetry.initialize();
  }, 100);
}
