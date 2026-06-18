"""Backtest schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class BacktestRun(BaseModel):
    strategy_id: str
    symbol: str = "BTC/USDT"
    timeframe: str = "1h"
    start_date: str = "2024-01-01"
    end_date: str = "2024-12-31"
    initial_capital: float = 10000.0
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
