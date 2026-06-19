"""APScheduler-based periodic task scheduler.

Runs independently from Celery — uses asyncio for periodic tasks
within the FastAPI process.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable, Awaitable
import asyncio

logger = logging.getLogger(__name__)

# Scheduled jobs registry
_scheduled_jobs: list[dict] = []
_scheduler_running = False
_scheduler_task: asyncio.Task | None = None


class PeriodicJob:
    """A simple periodic job that runs at a fixed interval."""

    def __init__(
        self,
        name: str,
        func: Callable[[], Awaitable[None]],
        interval_seconds: int,
        startup_delay: int = 0,
    ) -> None:
        self.name = name
        self.func = func
        self.interval_seconds = interval_seconds
        self.startup_delay = startup_delay
        self.last_run: datetime | None = None
        self.error_count = 0

    async def run(self) -> None:
        """Execute the job with error handling."""
        try:
            await self.func()
            self.error_count = 0
            self.last_run = datetime.now(timezone.utc)
            logger.debug("Job %s completed", self.name)
        except Exception as e:
            self.error_count += 1
            logger.error("Job %s failed (count=%d): %s", self.name, self.error_count, e)


def register_job(
    name: str,
    func: Callable[[], Awaitable[None]],
    interval_seconds: int,
    startup_delay: int = 0,
) -> None:
    """Register a periodic job."""
    _scheduled_jobs.append({
        "job": PeriodicJob(name, func, interval_seconds, startup_delay),
        "interval": interval_seconds,
    })
    logger.info("Registered job: %s (interval=%ds)", name, interval_seconds)


async def _scheduler_loop() -> None:
    """Main scheduler loop — runs all registered jobs at their intervals."""
    global _scheduler_running
    _scheduler_running = True

    # Wait for startup delays
    await asyncio.sleep(10)

    while _scheduler_running:
        now = datetime.now(timezone.utc)
        for entry in _scheduled_jobs:
            job: PeriodicJob = entry["job"]
            interval = entry["interval"]

            should_run = (
                job.last_run is None
                or (now - job.last_run).total_seconds() >= interval
            )

            if should_run:
                # Don't await — run as separate task to avoid blocking
                asyncio.create_task(job.run())

        # Check every 10 seconds
        await asyncio.sleep(10)


def start_scheduler() -> None:
    """Start the scheduler as a background task."""
    global _scheduler_task
    if _scheduler_task is not None and not _scheduler_task.done():
        logger.warning("Scheduler already running")
        return

    _scheduler_task = asyncio.ensure_future(_scheduler_loop())
    logger.info("Scheduler started with %d jobs", len(_scheduled_jobs))


def stop_scheduler() -> None:
    """Stop the scheduler."""
    global _scheduler_running, _scheduler_task
    _scheduler_running = False
    if _scheduler_task and not _scheduler_task.done():
        _scheduler_task.cancel()
    _scheduler_task = None
    logger.info("Scheduler stopped")


def get_scheduler_status() -> dict:
    """Get current scheduler and job status."""
    return {
        "running": _scheduler_running,
        "jobs": [
            {
                "name": entry["job"].name,
                "interval_seconds": entry["interval"],
                "last_run": entry["job"].last_run.isoformat() if entry["job"].last_run else None,
                "error_count": entry["job"].error_count,
            }
            for entry in _scheduled_jobs
        ],
    }


# ---------------------------------------------------------------------------
# Default job registrations
# ---------------------------------------------------------------------------

def register_default_jobs() -> None:
    """Register the standard periodic jobs for the system."""

    async def incremental_kline_update() -> None:
        """Fetch latest klines for all active exchange/symbol pairs."""
        from app.db.session import get_db_session
        from app.services.market import MarketService
        try:
            async with get_db_session() as db:
                svc = MarketService(db)
                await svc.incremental_update_all()
                await db.commit()
        except Exception as e:
            logger.error("incremental_kline_update failed: %s", e)

    async def sync_all_positions() -> None:
        """Sync positions for all active accounts."""
        from app.db.session import get_db_session
        from app.services.position import sync_positions
        from app.models.account import Account
        from sqlalchemy import select
        try:
            async with get_db_session() as db:
                result = await db.execute(select(Account).where(Account.is_active.is_(True)))
                accounts = result.scalars().all()
                for account in accounts:
                    try:
                        await sync_positions(db, str(account.id))
                    except Exception as e:
                        logger.error("sync_positions for %s failed: %s", account.id, e)
                await db.commit()
        except Exception as e:
            logger.error("sync_all_positions failed: %s", e)

    async def sync_all_orders() -> None:
        """Sync order statuses for all active accounts."""
        from app.db.session import get_db_session
        from app.services.position import sync_order_status
        from app.models.account import Account
        from sqlalchemy import select
        try:
            async with get_db_session() as db:
                result = await db.execute(select(Account).where(Account.is_active.is_(True)))
                accounts = result.scalars().all()
                for account in accounts:
                    try:
                        await sync_order_status(db, str(account.id))
                    except Exception as e:
                        logger.error("sync_order_status for %s failed: %s", account.id, e)
                await db.commit()
        except Exception as e:
            logger.error("sync_all_orders failed: %s", e)

    async def daily_account_snapshot() -> None:
        """Take daily account balance snapshots."""
        from app.db.session import get_db_session
        from app.services.position import sync_balance
        from app.models.account import Account
        from sqlalchemy import select
        try:
            async with get_db_session() as db:
                result = await db.execute(select(Account).where(Account.is_active.is_(True)))
                accounts = result.scalars().all()
                for account in accounts:
                    try:
                        await sync_balance(db, str(account.id))
                    except Exception as e:
                        logger.error("sync_balance for %s failed: %s", account.id, e)
                await db.commit()
        except Exception as e:
            logger.error("daily_account_snapshot failed: %s", e)

    # Register jobs with intervals
    register_job("incremental_kline_update", incremental_kline_update, interval_seconds=3600, startup_delay=30)
    register_job("sync_all_positions", sync_all_positions, interval_seconds=60, startup_delay=15)
    register_job("sync_all_orders", sync_all_orders, interval_seconds=60, startup_delay=10)
    register_job("daily_account_snapshot", daily_account_snapshot, interval_seconds=86400, startup_delay=60)
