"""Celery task definitions.

All tasks fall back to synchronous execution when Redis is unavailable.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.workers.celery_app import get_celery_app, is_redis_available

logger = logging.getLogger(__name__)

celery_app = get_celery_app()


# ---------------------------------------------------------------------------
# Task implementations (async, reusable)
# ---------------------------------------------------------------------------

async def _fetch_klines_impl(
    exchange_slug: str,
    symbol: str,
    timeframe: str = "1h",
    start_time: str | None = None,
    end_time: str | None = None,
) -> dict[str, Any]:
    """Download klines from exchange and store in DB."""
    from app.services.market import MarketService
    from app.db.session import get_db_session

    async with get_db_session() as db:
        svc = MarketService(db)
        count = await svc.fetch_and_store_klines(
            exchange_slug=exchange_slug,
            symbol=symbol,
            timeframe=timeframe,
            start_time=start_time,
            end_time=end_time,
        )
        return {"exchange": exchange_slug, "symbol": symbol, "timeframe": timeframe, "count": count}


async def _run_backtest_impl(
    strategy_id: str,
    symbol: str,
    timeframe: str,
    start_date: str,
    end_date: str,
    initial_capital: float = 100000.0,
    params: dict | None = None,
) -> dict[str, Any]:
    """Run a backtest for a strategy."""
    from app.api.backtest import run_backtest_sync
    from app.db.session import get_db_session

    async with get_db_session() as db:
        result = await run_backtest_sync(
            db=db,
            strategy_id=strategy_id,
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
            params=params,
        )
        return result


async def _sync_positions_impl(account_id: str) -> dict[str, Any]:
    """Sync positions from exchange."""
    from app.services.position import sync_positions
    from app.db.session import get_db_session

    async with get_db_session() as db:
        positions = await sync_positions(db, account_id)
        await db.commit()
        return {"account_id": account_id, "positions_synced": len(positions)}


async def _sync_orders_impl(account_id: str) -> dict[str, Any]:
    """Sync order statuses from exchange."""
    from app.services.position import sync_order_status
    from app.db.session import get_db_session

    async with get_db_session() as db:
        orders = await sync_order_status(db, account_id)
        await db.commit()
        return {"account_id": account_id, "orders_synced": len(orders)}


async def _sync_balance_impl(account_id: str) -> dict[str, Any]:
    """Sync account balance from exchange."""
    from app.services.position import sync_balance
    from app.db.session import get_db_session

    async with get_db_session() as db:
        balance = await sync_balance(db, account_id)
        await db.commit()
        return {"account_id": account_id, "balance": balance}


async def _health_check_impl() -> dict[str, Any]:
    """Run full health check."""
    from app.services.monitoring import full_health_check
    from app.db.session import get_db_session

    async with get_db_session() as db:
        return await full_health_check(db)


# ---------------------------------------------------------------------------
# Celery task wrappers (if Celery available)
# ---------------------------------------------------------------------------

if celery_app is not None:

    @celery_app.task(name="app.workers.tasks.fetch_klines_task", bind=True, max_retries=3)
    def fetch_klines_task(self, exchange_slug: str, symbol: str, timeframe: str = "1h",
                          start_time: str | None = None, end_time: str | None = None) -> dict:
        try:
            return asyncio.run(_fetch_klines_impl(exchange_slug, symbol, timeframe, start_time, end_time))
        except Exception as exc:
            logger.error("fetch_klines_task failed: %s", exc)
            raise self.retry(exc=exc, countdown=30)

    @celery_app.task(name="app.workers.tasks.run_backtest_task", bind=True, max_retries=1)
    def run_backtest_task(self, strategy_id: str, symbol: str, timeframe: str,
                          start_date: str, end_date: str, initial_capital: float = 100000.0,
                          params: dict | None = None) -> dict:
        try:
            return asyncio.run(_run_backtest_impl(strategy_id, symbol, timeframe, start_date, end_date, initial_capital, params))
        except Exception as exc:
            logger.error("run_backtest_task failed: %s", exc)
            raise self.retry(exc=exc, countdown=60)

    @celery_app.task(name="app.workers.tasks.sync_positions_task", bind=True, max_retries=2)
    def sync_positions_task(self, account_id: str) -> dict:
        try:
            return asyncio.run(_sync_positions_impl(account_id))
        except Exception as exc:
            logger.error("sync_positions_task failed: %s", exc)
            raise self.retry(exc=exc, countdown=15)

    @celery_app.task(name="app.workers.tasks.sync_orders_task", bind=True, max_retries=2)
    def sync_orders_task(self, account_id: str) -> dict:
        try:
            return asyncio.run(_sync_orders_impl(account_id))
        except Exception as exc:
            logger.error("sync_orders_task failed: %s", exc)
            raise self.retry(exc=exc, countdown=15)

    @celery_app.task(name="app.workers.tasks.sync_balance_task", bind=True, max_retries=2)
    def sync_balance_task(self, account_id: str) -> dict:
        try:
            return asyncio.run(_sync_balance_impl(account_id))
        except Exception as exc:
            logger.error("sync_balance_task failed: %s", exc)
            raise self.retry(exc=exc, countdown=15)

    @celery_app.task(name="app.workers.tasks.health_check_task")
    def health_check_task() -> dict:
        return asyncio.run(_health_check_impl())


# ---------------------------------------------------------------------------
# Task dispatcher — works with or without Celery/Redis
# ---------------------------------------------------------------------------

def dispatch_task(task_name: str, **kwargs: Any) -> dict[str, Any]:
    """Dispatch a task. Uses Celery if available, otherwise runs synchronously.

    Returns {\"task_id\": str} for async, or {\"result\": ...} for sync.
    """
    # Map task names to their async implementations
    task_map = {
        "fetch_klines": _fetch_klines_impl,
        "run_backtest": _run_backtest_impl,
        "sync_positions": _sync_positions_impl,
        "sync_orders": _sync_orders_impl,
        "sync_balance": _sync_balance_impl,
        "health_check": _health_check_impl,
    }

    if task_name not in task_map:
        raise ValueError(f"Unknown task: {task_name}")

    if is_redis_available() and celery_app is not None:
        # Dispatch to Celery worker
        celery_task_map = {
            "fetch_klines": fetch_klines_task,
            "run_backtest": run_backtest_task,
            "sync_positions": sync_positions_task,
            "sync_orders": sync_orders_task,
            "sync_balance": sync_balance_task,
            "health_check": health_check_task,
        }
        result = celery_task_map[task_name].delay(**kwargs)
        return {"task_id": result.id, "status": "dispatched"}
    else:
        # Run synchronously
        impl = task_map[task_name]
        result = asyncio.run(impl(**kwargs))
        return {"status": "completed_sync", "result": result}
