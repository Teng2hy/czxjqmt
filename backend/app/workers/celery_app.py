"""Celery worker configuration.

Requires Redis as broker. Falls back to synchronous execution if Redis is unavailable.
"""
from __future__ import annotations

import os
import logging

logger = logging.getLogger(__name__)

# Celery is optional — if Redis is not available, tasks run synchronously
_celery_app = None
_redis_available = False

try:
    from celery import Celery

    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    _celery_app = Celery(
        "xuanjing",
        broker=REDIS_URL,
        backend=REDIS_URL,
    )

    _celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        task_routes={
            "app.workers.tasks.fetch_klines_task": {"queue": "market"},
            "app.workers.tasks.run_backtest_task": {"queue": "compute"},
            "app.workers.tasks.sync_positions_task": {"queue": "sync"},
            "app.workers.tasks.sync_orders_task": {"queue": "sync"},
            "app.workers.tasks.sync_balance_task": {"queue": "sync"},
            "app.workers.tasks.health_check_task": {"queue": "monitor"},
        },
    )

    # Test Redis connection
    import redis
    r = redis.from_url(REDIS_URL, socket_connect_timeout=2)
    r.ping()
    _redis_available = True
    logger.info("Celery configured with Redis at %s", REDIS_URL)
except Exception as e:
    logger.info("Celery/Redis not available (%s). Tasks will run synchronously.", e)
    _celery_app = None
    _redis_available = False


def get_celery_app() -> Celery | None:
    """Get Celery app instance (None if Redis unavailable)."""
    return _celery_app


def is_redis_available() -> bool:
    """Check if Redis is available."""
    return _redis_available
