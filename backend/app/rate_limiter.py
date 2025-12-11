"""
Rate limiting middleware for API endpoints using slowapi
"""
import time
import redis
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request, HTTPException, Depends
from starlette.responses import JSONResponse
import os
from typing import Callable
import logging
from functools import wraps

logger = logging.getLogger(__name__)

# Redis client for rate limiting
redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    db=1,  # Use separate DB for rate limiting
    decode_responses=True
)

# Initialize rate limiter
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=f"redis://{os.getenv('REDIS_HOST', 'redis')}:{os.getenv('REDIS_PORT', '6379')}/1",
    default_limits=["1000/hour", "100/minute"]  # Default limits
)

# Custom rate limit exceeded handler
async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """
    Custom handler for rate limit exceeded errors
    """
    logger.warning(
        f"Rate limit exceeded for {get_remote_address(request)} on {request.url.path}: {exc.detail}"
    )
    
    return JSONResponse(
        status_code=429,
        content={
            "error": "Rate limit exceeded",
            "message": "Too many requests. Please try again later.",
            "retry_after": str(exc.retry_after) if hasattr(exc, 'retry_after') else "60",
            "limit": str(exc.limit) if hasattr(exc, 'limit') else "100",
            "reset": str(exc.reset) if hasattr(exc, 'reset') else str(int(time.time()) + 60)
        },
        headers={"Retry-After": str(exc.retry_after) if hasattr(exc, 'retry_after') else "60"}
    )

def create_rate_limit_decorator(limit: str):
    """
    Create a rate limit decorator that works with functions that may or may not have request parameter
    """
    def decorator(func):
        # Check if function already has request parameter
        import inspect
        sig = inspect.signature(func)
        has_request_param = 'request' in sig.parameters
        
        if has_request_param:
            # Use the standard slowapi decorator
            return limiter.limit(limit)(func)
        else:
            # Create a wrapper that adds request parameter
            @wraps(func)
            async def wrapper(*args, **kwargs):
                # Add request parameter if not present
                if 'request' not in kwargs:
                    # Try to extract request from kwargs or use a dummy
                    for arg in args:
                        if hasattr(arg, 'url'):  # Likely a Request object
                            kwargs['request'] = arg
                            break
                
                # Apply rate limiting
                return await limiter.limit(limit)(func)(*args, **kwargs)
            
            return wrapper
    
    return decorator

def setup_rate_limiting(app):
    """
    Setup rate limiting for FastAPI application
    """
    # Add rate limit exception handler
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.state.limiter = limiter
    
    logger.info("Rate limiting middleware initialized with Redis backend")

# Rate limit decorators for different endpoint types
def workflow_rate_limit(limit: str = "10/minute"):
    """
    Rate limit for workflow execution endpoints (more restrictive)
    """
    return limiter.limit(limit)

def api_rate_limit(limit: str = "100/minute"):
    """
    Rate limit for general API endpoints
    """
    return limiter.limit(limit)

def job_monitoring_rate_limit(limit: str = "200/minute"):
    """
    Rate limit for job monitoring endpoints (less restrictive)
    """
    return limiter.limit(limit)

def admin_rate_limit(limit: str = "50/minute"):
    """
    Rate limit for admin endpoints
    """
    return limiter.limit(limit)
