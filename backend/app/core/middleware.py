"""Global middleware for FastAPI: error handling, request logging, cache headers."""
from __future__ import annotations

import logging
import time
import traceback
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

# Paths that benefit from browser caching (immutable data)
_CACHEABLE_PREFIXES = (
    "/api/exchanges",
    "/api/instruments",
    "/api/dashboard",
    "/api/risk/rules",
    "/api/monitoring/health",
    "/api/monitoring/system",
)

# Paths that should never be cached
_NO_CACHE_PREFIXES = (
    "/api/orders",
    "/api/positions",
    "/api/alerts",
    "/api/circuit-breaker",
    "/api/live-guard",
)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Catches unhandled exceptions and returns a consistent JSON error response."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            response = await call_next(request)
            return response
        except Exception as exc:
            # Support BusinessException from app.core.errors
            try:
                from app.core.errors import BusinessException
                if isinstance(exc, BusinessException):
                    logger.warning(
                        "BusinessException on %s %s: [%s] %s",
                        request.method,
                        request.url.path,
                        exc.code.value,
                        exc.message,
                    )
                    from fastapi.responses import JSONResponse
                    return JSONResponse(
                        status_code=exc.http_status,
                        content=exc.to_dict(),
                    )
            except ImportError:
                pass

            logger.error(
                "Unhandled exception on %s %s: %s\n%s",
                request.method,
                request.url.path,
                str(exc),
                traceback.format_exc(),
            )
            from fastapi.responses import JSONResponse

            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "data": None,
                    "error": f"Internal server error: {type(exc).__name__}",
                },
            )


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs API requests with method, path, status and duration."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.monotonic()
        response = await call_next(request)
        duration_ms = (time.monotonic() - start) * 1000

        # Skip health check noise
        if request.url.path not in ("/health", "/api/monitoring/health"):
            logger.info(
                "%s %s → %d (%.1fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        return response


class CacheControlMiddleware(BaseHTTPMiddleware):
    """Adds appropriate Cache-Control headers based on path.

    - Immutable/reference data: 60s browser cache
    - Volatile data: no-cache (revalidate every time)
    - Other: no-store
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        path = request.url.path

        if request.method != "GET":
            response.headers["Cache-Control"] = "no-store"
            return response

        # Check cacheability
        for prefix in _CACHEABLE_PREFIXES:
            if path.startswith(prefix):
                response.headers["Cache-Control"] = "public, max-age=60"
                return response

        for prefix in _NO_CACHE_PREFIXES:
            if path.startswith(prefix):
                response.headers["Cache-Control"] = "no-cache"
                return response

        response.headers["Cache-Control"] = "no-store"
        return response


class SlowRequestMiddleware(BaseHTTPMiddleware):
    """Warns on requests that take longer than a threshold."""

    SLOW_THRESHOLD_MS = 2000  # 2 seconds

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.monotonic()
        response = await call_next(request)
        duration_ms = (time.monotonic() - start) * 1000

        if duration_ms > self.SLOW_THRESHOLD_MS:
            logger.warning(
                "Slow request: %s %s took %.0fms",
                request.method,
                request.url.path,
                duration_ms,
            )
        return response
