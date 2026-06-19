"""Simple in-memory rate limiter for FastAPI."""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Optional

from fastapi import HTTPException, Request


class RateLimiter:
    """Token-bucket rate limiter per client IP."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def _key(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def check(self, request: Request) -> Optional[str]:
        """Returns error message if rate limited, None if allowed."""
        key = self._key(request)
        now = time.monotonic()
        # Prune old entries
        self._buckets[key] = [
            t for t in self._buckets[key] if now - t < self.window_seconds
        ]
        if len(self._buckets[key]) >= self.max_requests:
            return f"Rate limit exceeded: {self.max_requests} requests per {self.window_seconds}s"
        self._buckets[key].append(now)
        return None


# Global rate limiter: 60 requests per minute
api_limiter = RateLimiter(max_requests=60, window_seconds=60)
# Strict limiter for write operations: 10 requests per minute
write_limiter = RateLimiter(max_requests=10, window_seconds=60)


def check_rate_limit(request: Request, limiter: RateLimiter = api_limiter) -> None:
    """Raise HTTP 429 if rate limit exceeded."""
    error = limiter.check(request)
    if error:
        raise HTTPException(status_code=429, detail=error)
