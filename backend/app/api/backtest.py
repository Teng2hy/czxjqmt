"""Backtest API — run backtests and parameter optimization."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backtest import (
    KlineBar,
    BacktestResult as BtResult,
    run_backtest,
    run_param_optimization,
    ParamOptimizeResult,
)
from app.db import get_db
from app.models import BacktestResult, Strategy
from app.schemas import ApiResponse, BacktestResultOut, BacktestRun
from app.schemas.backtest import BacktestDetailOut, ParamOptimizeRequest, ParamOptimizeOut

router = APIRouter()


@router.get("/backtest", response_model=ApiResponse[list[BacktestResultOut]])
async def list_backtest_results(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(BacktestResult).order_by(BacktestResult.created_at.desc()).limit(50)
    )
    results = result.scalars().all()
    return ApiResponse(data=[BacktestResultOut.model_validate(r) for r in results])


@router.get("/backtest/{result_id}", response_model=ApiResponse[BacktestDetailOut])
async def get_backtest_detail(result_id: str, db: AsyncSession = Depends(get_db)):
    """Get detailed backtest result with equity curve and trade list."""
    result = await db.get(BacktestResult, result_id)
    if not result:
        return ApiResponse(error="Backtest result not found")
    out = BacktestDetailOut.model_validate(result)
    return ApiResponse(data=out)


@router.post("/backtest/run", response_model=ApiResponse[BacktestDetailOut], status_code=201)
async def run_backtest_endpoint(body: BacktestRun, db: AsyncSession = Depends(get_db)):
    """Run a backtest and return detailed results."""
    strategy = await db.get(Strategy, body.strategy_id)

    # Generate klines (use real data if available, otherwise mock)
    klines = _generate_mock_klines(body.start_date, body.end_date, body.timeframe)

    # Run backtest
    stats: BtResult = run_backtest(
        klines=klines,
        strategy_type=strategy.type if strategy else "grid",
        params=strategy.params_json if strategy else {},
        initial_capital=body.initial_capital,
        commission_rate=body.commission_rate if hasattr(body, "commission_rate") else 0.001,
    )

    # Store result
    result = BacktestResult(
        strategy_id=body.strategy_id,
        symbol=body.symbol,
        timeframe=body.timeframe,
        start_date=body.start_date,
        end_date=body.end_date,
        initial_capital=body.initial_capital,
        final_capital=stats.final_equity,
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

    # Build detailed output
    detail = BacktestDetailOut(
        id=result.id,
        strategy_id=result.strategy_id,
        symbol=result.symbol,
        timeframe=result.timeframe,
        start_date=result.start_date,
        end_date=result.end_date,
        initial_capital=result.initial_capital,
        final_capital=result.final_capital,
        total_return=result.total_return,
        max_drawdown=result.max_drawdown,
        win_rate=result.win_rate,
        profit_factor=result.profit_factor,
        sharpe_ratio=result.sharpe_ratio,
        total_trades=result.total_trades,
        params_json=result.params_json,
        created_at=result.created_at,
        # Extended metrics
        sortino_ratio=stats.sortino_ratio,
        calmar_ratio=stats.calmar_ratio,
        avg_win=stats.avg_win,
        avg_loss=stats.avg_loss,
        max_consecutive_wins=stats.max_consecutive_wins,
        max_consecutive_losses=stats.max_consecutive_losses,
        # Chart data
        equity_curve=stats.equity_curve,
        drawdown_curve=stats.drawdown_curve,
        pnl_distribution=stats.pnl_distribution,
        daily_pnl=[{"date": d.date, "pnl": d.pnl, "trades": d.trades} for d in stats.daily_pnl],
        trade_count_by_day=stats.trade_count_by_day,
        trade_count_by_week=stats.trade_count_by_week,
    )

    return ApiResponse(data=detail)


@router.post("/backtest/optimize", response_model=ApiResponse[list[ParamOptimizeOut]])
async def run_optimization_endpoint(body: ParamOptimizeRequest, db: AsyncSession = Depends(get_db)):
    """Run parameter grid search optimization."""
    klines = _generate_mock_klines(body.start_date, body.end_date, body.timeframe)

    results = run_param_optimization(
        klines=klines,
        strategy_type=body.strategy_type,
        param_grid=body.param_grid,
        initial_capital=body.initial_capital,
        optimize_target=body.optimize_target,
    )

    out = [
        ParamOptimizeOut(
            param_combination=r.param_combination,
            total_return=r.total_return,
            sharpe_ratio=r.sharpe_ratio,
            max_drawdown=r.max_drawdown,
            win_rate=r.win_rate,
            total_trades=r.total_trades,
            profit_factor=r.profit_factor,
        )
        for r in results[:50]  # Limit to top 50
    ]

    return ApiResponse(data=out)


def _generate_mock_klines(start_date: str, end_date: str, timeframe: str) -> list[KlineBar]:
    """Generate mock kline data for backtesting (placeholder)."""
    start = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc)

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
