/**
 * API client with automatic OpenTelemetry tracing
 * Wraps fetch/axios calls with performance tracking and trace propagation
 */

import { frontendTelemetry } from './telemetry';

interface ApiOptions extends RequestInit {
  retries?: number;
  timeout?: number;
  telemetry?: {
    operationName?: string;
    attributes?: Record<string, string>;
  };
}

interface ApiResponse<T = any> {
  data: T;
  status: number;
  statusText: string;
  headers: Headers;
  duration: number;
  attempt: number;
}

/**
 * Enhanced fetch with automatic telemetry and retry logic
 */
export async function apiCall<T = any>(
  url: string,
  options: ApiOptions = {}
): Promise<ApiResponse<T>> {
  const {
    retries = 0,
    timeout = 30000,
    telemetry: telemetryOptions = {},
    ...fetchOptions
  } = options;

  const operationName = telemetryOptions.operationName || `api.${fetchOptions.method || 'GET'}`;
  let lastError: Error | null = null;

  for (let attempt = 0; attempt <= retries; attempt++) {
    const startTime = performance.now();

    try {
      const response = await frontendTelemetry.traceAsync(
        operationName,
        async (span) => {
          // Add telemetry attributes
          span.setAttribute('http.url', url);
          span.setAttribute('http.method', fetchOptions.method || 'GET');
          span.setAttribute('http.retry_attempt', attempt + 1);
          span.setAttribute('http.max_retries', retries + 1);
          
          if (telemetryOptions.attributes) {
            Object.entries(telemetryOptions.attributes).forEach(([key, value]) => {
              span.setAttribute(key, value);
            });
          }

          // Add traceparent header for distributed tracing
          const headers = frontendTelemetry.addTraceparentToHeaders(
            fetchOptions.headers as Record<string, string> || {}
          );

          // Create abort controller for timeout
          const controller = new AbortController();
          const timeoutId = setTimeout(() => controller.abort(), timeout);

          try {
            const response = await fetch(url, {
              ...fetchOptions,
              headers,
              signal: controller.signal,
            });

            clearTimeout(timeoutId);
            span.setAttribute('http.status_code', response.status);

            if (!response.ok) {
              const errorText = await response.text();
              span.setAttribute('http.error', errorText);
              throw new Error(`HTTP ${response.status}: ${response.statusText} - ${errorText}`);
            }

            return response;
          } catch (error) {
            clearTimeout(timeoutId);
            throw error;
          }
        },
        telemetryOptions.attributes,
        // @ts-ignore - SpanKind is not exported correctly from the web package
        'CLIENT'
      );

      const duration = performance.now() - startTime;
      const data = await response.json();

      // Log successful API call
      frontendTelemetry.trackApiCall(
        url,
        fetchOptions.method || 'GET',
        response.status,
        duration
      );

      return {
        data,
        status: response.status,
        statusText: response.statusText,
        headers: response.headers,
        duration,
        attempt: attempt + 1,
      };
    } catch (error) {
      const duration = performance.now() - startTime;
      lastError = error instanceof Error ? error : new Error(String(error));

      // Log failed attempt
      frontendTelemetry.logPerformance(
        `${operationName}_error`,
        duration,
        {
          url,
          method: fetchOptions.method || 'GET',
          attempt: attempt + 1,
          error: lastError.message,
          is_timeout: lastError.name === 'AbortError',
        }
      );

      // If this is the last attempt, throw the error
      if (attempt === retries) {
        throw lastError;
      }

      // Exponential backoff with jitter
      const baseDelay = Math.min(1000 * Math.pow(2, attempt), 5000);
      const jitter = Math.random() * 0.1 * baseDelay;
      await new Promise(resolve => setTimeout(resolve, baseDelay + jitter));
    }
  }

  // This should never be reached, but TypeScript requires it
  throw lastError || new Error('Unknown error in apiCall');
}

/**
 * Convenience methods for common HTTP operations
 */
export const api = {
  get: <T = any>(url: string, options: Omit<ApiOptions, 'method'> = {}) =>
    apiCall<T>(url, { ...options, method: 'GET' }),

  post: <T = any>(url: string, data?: any, options: Omit<ApiOptions, 'body' | 'method'> = {}) =>
    apiCall<T>(url, {
      ...options,
      method: 'POST',
      body: data ? JSON.stringify(data) : undefined,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    }),

  put: <T = any>(url: string, data?: any, options: Omit<ApiOptions, 'body' | 'method'> = {}) =>
    apiCall<T>(url, {
      ...options,
      method: 'PUT',
      body: data ? JSON.stringify(data) : undefined,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    }),

  delete: <T = any>(url: string, options: Omit<ApiOptions, 'method'> = {}) =>
    apiCall<T>(url, { ...options, method: 'DELETE' }),

  patch: <T = any>(url: string, data?: any, options: Omit<ApiOptions, 'body' | 'method'> = {}) =>
    apiCall<T>(url, {
      ...options,
      method: 'PATCH',
      body: data ? JSON.stringify(data) : undefined,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    }),
};

/**
 * Workflow-specific API methods with automatic telemetry
 */
export const workflowApi = {
  // Execute workflow
  execute: (blocks: any[], name?: string) =>
    api.post('/api/workflows/execute', { blocks, name }, {
      telemetry: {
        operationName: 'workflow.execute',
        attributes: {
          'workflow.blocks_count': blocks.length.toString(),
          'workflow.name': name || 'Untitled',
          'workflow.block_types': blocks.map(b => b.type).join(','),
        },
      },
    }),

  // Get job status
  getJob: (jobId: string) =>
    api.get(`/api/jobs/${jobId}`, {
      telemetry: {
        operationName: 'workflow.get_job',
        attributes: {
          'workflow.job_id': jobId,
        },
      },
    }),

  // List jobs
  listJobs: () =>
    api.get('/api/jobs', {
      telemetry: {
        operationName: 'workflow.list_jobs',
      },
    }),

  // Get job result
  getJobResult: (jobId: string) =>
    api.get(`/api/jobs/${jobId}/result`, {
      telemetry: {
        operationName: 'workflow.get_result',
        attributes: {
          'workflow.job_id': jobId,
        },
      },
    }),

  // Get available blocks
  getBlocks: () =>
    api.get('/api/blocks', {
      telemetry: {
        operationName: 'workflow.get_blocks',
      },
    }),

  // Get performance stats
  getPerformanceStats: () =>
    api.get('/api/performance-stats', {
      telemetry: {
        operationName: 'performance.get_stats',
      },
    }),
};

/**
 * Performance monitoring utilities
 */
export const performanceMonitor = {
  // Measure API performance over time
  measureApiPerformance: async (url: string, iterations = 5) => {
    const results = [];
    
    for (let i = 0; i < iterations; i++) {
      const start = performance.now();
      try {
        await api.get(url);
        const duration = performance.now() - start;
        results.push({ duration, success: true, iteration: i + 1 });
      } catch (error) {
        const duration = performance.now() - start;
        results.push({ duration, success: false, error, iteration: i + 1 });
      }
    }

    const successfulResults = results.filter(r => r.success);
    const avgDuration = successfulResults.reduce((sum, r) => sum + r.duration, 0) / successfulResults.length;
    const minDuration = Math.min(...successfulResults.map(r => r.duration));
    const maxDuration = Math.max(...successfulResults.map(r => r.duration));
    const successRate = successfulResults.length / results.length;

    return {
      url,
      iterations,
      successRate,
      avgDuration,
      minDuration,
      maxDuration,
      results,
    };
  },

  // Compare frontend vs backend performance
  compareFrontendBackend: async (apiUrl: string) => {
    // Measure frontend request time
    const frontendStart = performance.now();
    const response = await api.get(apiUrl, {
      telemetry: {
        operationName: 'performance.frontend_measure',
      },
    });
    const frontendDuration = performance.now() - frontendStart;

    // Get backend performance stats
    const backendStats = await workflowApi.getPerformanceStats();

    return {
      frontend: {
        duration: frontendDuration,
        response,
      },
      backend: backendStats.data,
      comparison: {
        frontend_vs_backend_ratio: frontendDuration / (backendStats.data.performance_stats?.avg_ms || 1),
      },
    };
  },
};

export default api;
