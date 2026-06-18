"""Dashboard schemas."""
from __future__ import annotations

from pydantic import BaseModel


class DashboardData(BaseModel):
    active_strategies: int = 0
    open_positions: int = 0
    total_pnl: float = 0
    today_orders: int = 0
    risk_alerts: int = 0
    paper_pnl: float = 0
