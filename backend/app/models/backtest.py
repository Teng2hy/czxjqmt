"""BacktestResult model."""
from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class BacktestResult(Base):
    __tablename__ = "backtest_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    strategy_id: Mapped[str] = mapped_column(String(36), ForeignKey("strategies.id", ondelete="CASCADE"))
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(10), nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    initial_capital: Mapped[float] = mapped_column(Numeric(20, 2), nullable=False)
    final_capital: Mapped[float] = mapped_column(Numeric(20, 2), nullable=False)
    total_return: Mapped[float | None] = mapped_column(Numeric(10, 4))
    max_drawdown: Mapped[float | None] = mapped_column(Numeric(10, 4))
    win_rate: Mapped[float | None] = mapped_column(Numeric(10, 4))
    profit_factor: Mapped[float | None] = mapped_column(Numeric(10, 4))
    sharpe_ratio: Mapped[float | None] = mapped_column(Numeric(10, 4))
    total_trades: Mapped[int | None] = mapped_column(Integer)
    params_json: Mapped[dict | None] = mapped_column(JSONB)
    trades_json: Mapped[dict | None] = mapped_column(JSONB)
    equity_curve_json: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
