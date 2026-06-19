"""Global error handling middleware for FastAPI."""
from __future__ import annotations

import logging
import traceback
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Catches unhandled exceptions and returns a consistent JSON error response."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            response = await call_next(request)
            return response
        except Exception as exc:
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
        import time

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
