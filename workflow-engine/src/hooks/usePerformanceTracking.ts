/**
 * React hooks for performance tracking with OpenTelemetry
 */

import { useEffect, useRef, useCallback, useState } from 'react';
import { frontendTelemetry } from '@/lib/telemetry';

interface PerformanceMetrics {
  renderTime: number;
  renderCount: number;
  lastRenderTime: number;
}

/**
 * Hook to track React component performance
 */
export function useComponentPerformance(componentName: string) {
  const renderCount = useRef(0);
  const renderStart = useRef<number>(0);
  const metrics = useRef<PerformanceMetrics>({
    renderTime: 0,
    renderCount: 0,
    lastRenderTime: 0,
  });

  useEffect(() => {
    renderCount.current += 1;
    metrics.current.renderCount = renderCount.current;
    
    // Track render time
    const renderEnd = performance.now();
    if (renderStart.current > 0) {
      const renderTime = renderEnd - renderStart.current;
      metrics.current.renderTime = renderTime;
      metrics.current.lastRenderTime = renderTime;
      
      // Log to telemetry
      frontendTelemetry.trackComponentRender(componentName, renderTime);
      
      // Log in development
      if (process.env.NODE_ENV === 'development') {
        console.log(`Component ${componentName} rendered in ${renderTime.toFixed(2)}ms (render #${renderCount.current})`);
      }
    }
    
    renderStart.current = performance.now();
  });

  return metrics.current;
}

/**
 * Hook to track async operations with performance metrics
 */
export function useAsyncPerformance<T>(
  operationName: string,
  asyncFn: () => Promise<T>,
  dependencies: any[] = []
) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [data, setData] = useState<T | null>(null);
  const metrics = useRef<{ duration: number; lastCall: number }>({
    duration: 0,
    lastCall: 0,
  });

  const execute = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    
    const startTime = performance.now();
    
    try {
      const result = await frontendTelemetry.traceAsync(
        `async.${operationName}`,
        async (span) => {
          span.setAttribute('operation.name', operationName);
          return await asyncFn();
        }
      );
      
      const duration = performance.now() - startTime;
      metrics.current.duration = duration;
      metrics.current.lastCall = Date.now();
      
      setData(result);
      frontendTelemetry.logPerformance(operationName, duration);
      
      return result;
    } catch (err) {
      const duration = performance.now() - startTime;
      const error = err instanceof Error ? err : new Error(String(err));
      
      setError(error);
      frontendTelemetry.logPerformance(`${operationName}_error`, duration, {
        error: error.message,
      });
      
      throw error;
    } finally {
      setIsLoading(false);
    }
  }, dependencies);

  useEffect(() => {
    execute();
  }, [execute]);

  return {
    data,
    isLoading,
    error,
    metrics: metrics.current,
    retry: execute,
  };
}

/**
 * Hook to track user interactions
 */
export function useInteractionTracking() {
  const trackClick = useCallback((element: string, additionalData?: Record<string, any>) => {
    const startTime = performance.now();
    
    return frontendTelemetry.traceAsync(
      'user.click',
      async (span) => {
        span.setAttribute('user.interaction.element', element);
        span.setAttribute('user.interaction.type', 'click');
        
        if (additionalData) {
          Object.entries(additionalData).forEach(([key, value]) => {
            span.setAttribute(`user.interaction.${key}`, String(value));
          });
        }
        
        // Simulate processing time
        await new Promise(resolve => setTimeout(resolve, 0));
        
        const duration = performance.now() - startTime;
        frontendTelemetry.trackUserInteraction('click', element, duration);
      }
    );
  }, []);

  const trackFormSubmit = useCallback((formName: string, fieldCount?: number) => {
    return frontendTelemetry.traceAsync(
      'user.form_submit',
      async (span) => {
        span.setAttribute('user.interaction.form_name', formName);
        span.setAttribute('user.interaction.type', 'form_submit');
        
        if (fieldCount) {
          span.setAttribute('user.interaction.field_count', fieldCount);
        }
        
        const startTime = performance.now();
        
        // Simulate form processing
        await new Promise(resolve => setTimeout(resolve, 0));
        
        const duration = performance.now() - startTime;
        frontendTelemetry.trackUserInteraction('form_submit', formName, duration);
      }
    );
  }, []);

  const trackNavigation = useCallback((from: string, to: string) => {
    return frontendTelemetry.traceAsync(
      'user.navigation',
      async (span) => {
        span.setAttribute('user.navigation.from', from);
        span.setAttribute('user.navigation.to', to);
        
        const startTime = performance.now();
        
        // Simulate navigation processing
        await new Promise(resolve => setTimeout(resolve, 0));
        
        const duration = performance.now() - startTime;
        frontendTelemetry.trackUserInteraction('navigation', `${from} -> ${to}`, duration);
      }
    );
  }, []);

  return {
    trackClick,
    trackFormSubmit,
    trackNavigation,
  };
}

/**
 * Hook to track API calls with automatic retry and performance metrics
 */
export function useApiPerformance<T>(
  url: string,
  options?: RequestInit & { retries?: number }
) {
  const [data, setData] = useState<T | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const metrics = useRef<{
    attempts: number;
    totalDuration: number;
    lastDuration: number;
    successRate: number;
  }>({
    attempts: 0,
    totalDuration: 0,
    lastDuration: 0,
    successRate: 0,
  });

  const execute = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    
    const maxRetries = options?.retries || 0;
    let lastError: Error | null = null;
    
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      const startTime = performance.now();
      metrics.current.attempts++;
      
      try {
        const response = await frontendTelemetry.traceAsync(
          `api.request`,
          async (span) => {
            span.setAttribute('http.url', url);
            span.setAttribute('http.method', options?.method || 'GET');
            span.setAttribute('http.retry_attempt', attempt + 1);
            span.setAttribute('http.max_retries', maxRetries + 1);
            
            // Add traceparent header
            const headers = frontendTelemetry.addTraceparentToHeaders(
              options?.headers as Record<string, string> || {}
            );
            
            const response = await fetch(url, {
              ...options,
              headers,
            });
            
            span.setAttribute('http.status_code', response.status);
            
            if (!response.ok) {
              throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            return response.json();
          }
        );
        
        const duration = performance.now() - startTime;
        metrics.current.lastDuration = duration;
        metrics.current.totalDuration += duration;
        
        // Calculate success rate
        if (metrics.current.attempts > 0) {
          metrics.current.successRate = 1 / metrics.current.attempts;
        }
        
        setData(response);
        frontendTelemetry.trackApiCall(url, options?.method || 'GET', 200, duration);
        
        return response;
      } catch (err) {
        const duration = performance.now() - startTime;
        lastError = err instanceof Error ? err : new Error(String(err));
        
        frontendTelemetry.trackApiCall(
          url,
          options?.method || 'GET',
          0, // Error status
          duration
        );
        
        if (attempt === maxRetries) {
          setError(lastError);
          throw lastError;
        }
        
        // Exponential backoff
        await new Promise(resolve => 
          setTimeout(resolve, Math.min(1000 * Math.pow(2, attempt), 5000))
        );
      }
    }
  }, [url, options]);

  useEffect(() => {
    execute();
  }, [execute]);

  return {
    data,
    isLoading,
    error,
    metrics: metrics.current,
    retry: execute,
  };
}
