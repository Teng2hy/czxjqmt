"""Backtest API."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backtest import BacktestEngine, KlineBar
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
async def run_backtest(body: BacktestRun, db: AsyncSession = Depends(get_db)):
    # Get strategy
    strategy = await db.get(Strategy, body.strategy_id)

    # Generate simulated klines for backtest
    klines = _generate_mock_klines(body.start_date, body.end_date, body.timeframe)

    # Run backtest
    engine = BacktestEngine()
    stats = engine.run(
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
        final_capital=stats.final_capital,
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
    """Generate mock kline data for backtesting when real data is not available."""
    bars: list[KlineBar] = []
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    price = 30000.0

    current = start
    delta_map = {"1m": timedelta(minutes=1), "5m": timedelta(minutes=5),
                 "15m": timedelta(minutes=15), "1h": timedelta(hours=1),
                 "4h": timedelta(hours=4), "1d": timedelta(days=1)}
    delta = delta_map.get(timeframe, timedelta(hours=1))

    while current < end:
        change = random.gauss(0, 0.01)
        high = price * (1 + abs(change) + random.uniform(0, 0.005))
        low = price * (1 - abs(change) - random.uniform(0, 0.005))
        close = price * (1 + change)
        volume = random.uniform(100, 10000)

        bars.append(KlineBar(
            timestamp=current.strftime("%Y-%m-%dT%H:%M:%SZ"),
            open=round(price, 2),
            high=round(high, 2),
            low=round(low, 2),
            close=round(close, 2),
            volume=round(volume, 2),
        ))
        price = close
        current += delta

    return bars
