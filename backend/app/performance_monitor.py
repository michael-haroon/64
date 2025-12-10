import time
import logging
from typing import Dict, List, Any
from functools import wraps

logger = logging.getLogger(__name__)

class PerformanceMonitor:
    def __init__(self):
        self.timings: Dict[str, List[float]] = {}
        self.counters: Dict[str, int] = {}
        
    def time_async_function(self, operation_name: str):
        """Decorator to time async functions"""
        def decorator(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = await func(*args, **kwargs)
                    return result
                finally:
                    end_time = time.time()
                    duration_ms = (end_time - start_time) * 1000
                    self.timings.setdefault(operation_name, []).append(duration_ms)
                    logger.debug(f"{operation_name} took {duration_ms:.2f}ms")
            return wrapper
        return decorator
    
    def time_function(self, operation_name: str):
        """Decorator to time sync functions"""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    end_time = time.time()
                    duration_ms = (end_time - start_time) * 1000
                    self.timings.setdefault(operation_name, []).append(duration_ms)
                    logger.debug(f"{operation_name} took {duration_ms:.2f}ms")
            return wrapper
        return decorator
    
    def increment_counter(self, counter_name: str, value: int = 1):
        """Increment a counter"""
        self.counters[counter_name] = self.counters.get(counter_name, 0) + value
    
    def get_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        stats = {
            "counters": self.counters.copy(),
            "timings": {}
        }
        
        for operation, times in self.timings.items():
            if times:
                stats["timings"][operation] = {
                    "count": len(times),
                    "avg_ms": sum(times) / len(times),
                    "min_ms": min(times),
                    "max_ms": max(times),
                    "total_ms": sum(times)
                }
        
        return stats
    
    def reset(self):
        """Reset all metrics"""
        self.timings.clear()
        self.counters.clear()

perf_monitor = PerformanceMonitor()
