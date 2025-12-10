import time
import functools
from typing import Dict, Any, Callable
import logging
from opentelemetry import trace

logger = logging.getLogger(__name__)

class PerformanceMonitor:
    def __init__(self):
        self.timings: Dict[str, list] = {}
    
    def time_function(self, category: str = "function"):
        """Decorator to time function execution with OpenTelemetry integration"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # Get current span for trace context
                span = trace.get_current_span()
                
                start_time = time.perf_counter()
                start_time_ns = time.perf_counter_ns()
                
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    end_time = time.perf_counter()
                    end_time_ns = time.perf_counter_ns()
                    duration = (end_time - start_time) * 1000  # Convert to milliseconds
                    duration_ns = end_time_ns - start_time_ns
                    
                    if category not in self.timings:
                        self.timings[category] = []
                    self.timings[category].append(duration)
                    
                    # Add to OpenTelemetry span
                    if span:
                        span.set_attribute(f"perf.{category}_duration_ms", duration)
                        span.set_attribute(f"perf.{category}_duration_ns", duration_ns)
                        span.set_attribute(f"perf.{category}_function", func.__name__)
                    
                    logger.info(f"{category} '{func.__name__}' executed in {duration:.2f}ms")
            return wrapper
        return decorator
    
    def time_async_function(self, category: str = "async_function"):
        """Decorator to time async function execution with OpenTelemetry integration"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                # Get current span for trace context
                span = trace.get_current_span()
                
                start_time = time.perf_counter()
                start_time_ns = time.perf_counter_ns()
                
                try:
                    result = await func(*args, **kwargs)
                    return result
                finally:
                    end_time = time.perf_counter()
                    end_time_ns = time.perf_counter_ns()
                    duration = (end_time - start_time) * 1000  # Convert to milliseconds
                    duration_ns = end_time_ns - start_time_ns
                    
                    if category not in self.timings:
                        self.timings[category] = []
                    self.timings[category].append(duration)
                    
                    # Add to OpenTelemetry span
                    if span:
                        span.set_attribute(f"perf.{category}_duration_ms", duration)
                        span.set_attribute(f"perf.{category}_duration_ns", duration_ns)
                        span.set_attribute(f"perf.{category}_function", func.__name__)
                    
                    logger.info(f"{category} '{func.__name__}' executed in {duration:.2f}ms")
            return wrapper
        return decorator
    
    def get_stats(self) -> Dict[str, Dict[str, float]]:
        """Get performance statistics"""
        stats = {}
        for category, times in self.timings.items():
            if times:
                stats[category] = {
                    "count": len(times),
                    "avg_ms": sum(times) / len(times),
                    "min_ms": min(times),
                    "max_ms": max(times),
                    "p50_ms": sorted(times)[len(times) // 2],
                    "p95_ms": sorted(times)[int(len(times) * 0.95)],
                    "p99_ms": sorted(times)[int(len(times) * 0.99)],
                }
        return stats
    
    def reset(self):
        """Reset all timing data"""
        self.timings.clear()

# Global performance monitor instance
perf_monitor = PerformanceMonitor()
