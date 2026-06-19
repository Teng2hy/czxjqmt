"""Backtest schemas — run, results, and optimization."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class BacktestRun(BaseModel):
    strategy_id: str
    symbol: str = "BTC/USDT"
    timeframe: str = "1h"
    start_date: str = "2024-01-01"
    end_date: str = "2024-12-31"
    initial_capital: float = 10000.0
    commission_rate: float = 0.001
    params_override: dict | None = None


class BacktestResultOut(BaseModel):
    id: str
    strategy_id: str
    symbol: str
    timeframe: str
    start_date: str
    end_date: str
    initial_capital: float
    final_capital: float
    total_return: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    sharpe_ratio: float | None = None
    total_trades: int
    params_json: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class BacktestDetailOut(BacktestResultOut):
    """Extended backtest result with chart data and detailed metrics."""
    # Extended metrics
    sortino_ratio: float | None = None
    calmar_ratio: float | None = None
    avg_win: float | None = None
    avg_loss: float | None = None
    max_consecutive_wins: int | None = None
    max_consecutive_losses: int | None = None

    # Chart data
    equity_curve: list[dict[str, Any]] = Field(default_factory=list)
    drawdown_curve: list[dict[str, Any]] = Field(default_factory=list)
    pnl_distribution: list[float] = Field(default_factory=list)
    daily_pnl: list[dict[str, Any]] = Field(default_factory=list)
    trade_count_by_day: dict[str, int] = Field(default_factory=dict)
    trade_count_by_week: dict[str, int] = Field(default_factory=dict)


class ParamOptimizeRequest(BaseModel):
    """Parameter grid search request."""
    strategy_type: str
    symbol: str = "BTC/USDT"
    timeframe: str = "1h"
    start_date: str = "2024-01-01"
    end_date: str = "2024-12-31"
    initial_capital: float = 10000.0
    param_grid: dict[str, list[Any]] = Field(
        ...,
        description="Parameter grid: {'param_name': [value1, value2, ...]}",
    )
    optimize_target: str = Field(
        "sharpe_ratio",
        description="Optimization target: total_return, sharpe_ratio, win_rate, profit_factor",
    )


class ParamOptimizeOut(BaseModel):
    """Single parameter combination result."""
    param_combination: dict[str, Any]
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    total_trades: int
    profit_factor: float
