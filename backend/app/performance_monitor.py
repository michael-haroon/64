import time
import functools
from typing import Dict, Any, Callable
import logging

logger = logging.getLogger(__name__)

class PerformanceMonitor:
    def __init__(self):
        self.timings: Dict[str, list] = {}
    
    def time_function(self, category: str = "function"):
        """Decorator to time function execution"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.perf_counter()
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    end_time = time.perf_counter()
                    duration = (end_time - start_time) * 1000  # Convert to milliseconds
                    
                    if category not in self.timings:
                        self.timings[category] = []
                    self.timings[category].append(duration)
                    
                    logger.info(f"{category} '{func.__name__}' executed in {duration:.2f}ms")
            return wrapper
        return decorator
    
    def time_async_function(self, category: str = "async_function"):
        """Decorator to time async function execution"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                start_time = time.perf_counter()
                try:
                    result = await func(*args, **kwargs)
                    return result
                finally:
                    end_time = time.perf_counter()
                    duration = (end_time - start_time) * 1000  # Convert to milliseconds
                    
                    if category not in self.timings:
                        self.timings[category] = []
                    self.timings[category].append(duration)
                    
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
                    "total_ms": sum(times),
                    "avg_ms": sum(times) / len(times),
                    "min_ms": min(times),
                    "max_ms": max(times)
                }
        return stats
    
    def reset(self):
        """Reset all timings"""
        self.timings.clear()

# Global performance monitor instance
perf_monitor = PerformanceMonitor()
