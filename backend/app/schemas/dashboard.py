"""Dashboard schemas — extended for Dashboard Pro."""
from __future__ import annotations

from pydantic import BaseModel


class DashboardData(BaseModel):
    active_strategies: int = 0
    open_positions: int = 0
    total_pnl: float = 0
    today_orders: int = 0
    risk_alerts: int = 0
    paper_pnl: float = 0


class DashboardProData(BaseModel):
    """Rich dashboard data for the big-screen / pro view."""
    # Core metrics
    total_equity: float = 0
    today_pnl: float = 0
    total_return_pct: float = 0
    active_strategies: int = 0
    open_positions: int = 0
    today_trades: int = 0
    risk_level: str = "low"  # low / medium / high / critical

    # Position distribution by symbol
    position_distribution: list[dict] = []  # [{symbol, value, pct}]

    # PnL distribution (histogram bins)
    pnl_distribution: list[dict] = []  # [{range, count}]

    # Equity curve (last 30 data points)
    equity_curve: list[dict] = []  # [{date, equity, pnl}]

    # Drawdown curve
    drawdown_curve: list[dict] = []  # [{date, drawdown}]

    # Recent alerts (last 10)
    recent_alerts: list[dict] = []  # [{id, level, message, created_at}]

    # Strategy performance summary
    strategy_performance: list[dict] = []  # [{name, pnl, win_rate, trades}]
