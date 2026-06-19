"""Backtest API."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backtest import KlineBar, BacktestResult as BtResult, run_backtest
from app.db import get_db
from app.models import BacktestResult, Strategy
from app.schemas import ApiResponse, BacktestResultOut, BacktestRun

router = APIRouter()


@router.get("/backtest", response_model=ApiResponse[list[BacktestResultOut]])
async def list_backtest_results(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(BacktestResult).order_by(BacktestResult.created_at.desc()).limit(50)
    )
    results = result.scalars().all()
    return ApiResponse(data=[BacktestResultOut.model_validate(r) for r in results])


@router.post("/backtest/run", response_model=ApiResponse[BacktestResultOut], status_code=201)
async def run_backtest_endpoint(body: BacktestRun, db: AsyncSession = Depends(get_db)):
    # Get strategy
    strategy = await db.get(Strategy, body.strategy_id)

    # Generate simulated klines for backtest
    klines = _generate_mock_klines(body.start_date, body.end_date, body.timeframe)

    # Run backtest using the function-based API
    stats: BtResult = run_backtest(
        klines=klines,
        strategy_type=strategy.type if strategy else "grid",
        params=strategy.params_json if strategy else {},
        initial_capital=body.initial_capital,
    )

    # Store result
    result = BacktestResult(
        strategy_id=body.strategy_id,
        symbol=body.symbol,
        timeframe=body.timeframe,
        start_date=body.start_date,
        end_date=body.end_date,
        initial_capital=body.initial_capital,
        final_capital=stats.final_capital if hasattr(stats, "final_capital") else body.initial_capital,
        total_return=stats.total_return,
        max_drawdown=stats.max_drawdown,
        win_rate=stats.win_rate,
        profit_factor=stats.profit_factor,
        sharpe_ratio=stats.sharpe_ratio,
        total_trades=stats.total_trades,
        params_json=strategy.params_json if strategy else {},
    )
    db.add(result)
    await db.flush()
    await db.refresh(result)

    return ApiResponse(data=BacktestResultOut.model_validate(result))


def _generate_mock_klines(start_date: str, end_date: str, timeframe: str) -> list[KlineBar]:
    """Generate mock kline data for backtesting (placeholder)."""
    start = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc)

    # Determine bar interval in minutes
    interval_map = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
    interval = interval_map.get(timeframe, 60)

    klines: list[KlineBar] = []
    current = start
    price = 30000.0

    while current < end:
        change_pct = random.gauss(0, 0.02)
        open_price = price
        high = price * (1 + abs(random.gauss(0, 0.01)))
        low = price * (1 - abs(random.gauss(0, 0.01)))
        close = price * (1 + change_pct)
        volume = random.uniform(100, 10000)

        klines.append(KlineBar(
            timestamp=current,
            open=open_price,
            high=high,
            low=low,
            close=close,
            volume=volume,
        ))
        price = close
        current += timedelta(minutes=interval)

    return klines
