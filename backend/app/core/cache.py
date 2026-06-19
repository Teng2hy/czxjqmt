"""Lightweight in-memory response cache for FastAPI.

Caches GET responses for a configurable TTL. Uses a simple dict with
timestamp-based expiry — no external dependencies required.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Any

logger = logging.getLogger(__name__)

_cache: dict[str, tuple[float, Any]] = {}


def _make_key(path: str, query: dict[str, Any] | None = None) -> str:
    raw = path
    if query:
        raw += json.dumps(query, sort_keys=True, default=str)
    return hashlib.md5(raw.encode()).hexdigest()


def get_cached(key: str, ttl: float) -> Any | None:
    """Return cached value if it exists and has not expired."""
    entry = _cache.get(key)
    if entry is None:
        return None
    ts, value = entry
    if time.monotonic() - ts > ttl:
        del _cache[key]
        return None
    return value


def set_cached(key: str, value: Any) -> None:
    """Store a value in the cache."""
    _cache[key] = (time.monotonic(), value)
    # Evict expired entries periodically (every 100 writes)
    if len(_cache) > 500:
        _evict_expired()


def _evict_expired() -> None:
    now = time.monotonic()
    expired = [k for k, (ts, _) in _cache.items() if now - ts > 300]
    for k in expired:
        del _cache[k]
    if expired:
        logger.debug("Evicted %d expired cache entries", len(expired))


def cache_response(path: str, ttl: float, query: dict[str, Any] | None = None) -> Any | None:
    """Convenience: check if a cached response exists for the given path."""
    key = _make_key(path, query)
    return get_cached(key, ttl)


def store_response(path: str, data: Any, query: dict[str, Any] | None = None) -> None:
    """Convenience: store a response in cache."""
    key = _make_key(path, query)
    set_cached(key, data)


def clear_cache() -> int:
    """Clear all cached entries. Returns number of entries cleared."""
    count = len(_cache)
    _cache.clear()
    return count
