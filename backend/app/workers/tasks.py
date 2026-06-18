"""Celery tasks for background processing."""
from __future__ import annotations

import logging

from app.workers import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="app.workers.run_backtest")
def run_backtest_task(self, strategy_id: str, symbol: str, timeframe: str,
                      start_date: str, end_date: str, initial_capital: float,
                      params_override: dict | None = None) -> dict:
    """Background task: run a backtest."""
    logger.info(f"Backtest task started: strategy={strategy_id}, symbol={symbol}")
    # Actual backtest execution would be implemented here
    return {"status": "completed", "strategy_id": strategy_id}


@celery_app.task(bind=True, name="app.workers.sync_klines")
def sync_klines_task(self, exchange_slug: str, symbol: str, timeframe: str, limit: int = 500) -> dict:
    """Background task: sync historical klines."""
    logger.info(f"Kline sync started: {exchange_slug}/{symbol}/{timeframe}")
    return {"status": "completed", "symbol": symbol}


@celery_app.task(bind=True, name="app.workers.execute_strategy_tick")
def execute_strategy_tick(self, strategy_id: str) -> dict:
    """Background task: execute a single strategy tick."""
    logger.info(f"Strategy tick: {strategy_id}")
    return {"status": "completed", "strategy_id": strategy_id}
