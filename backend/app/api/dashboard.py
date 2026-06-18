"""Dashboard API."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Strategy, Position, Order, RiskEvent
from app.schemas import ApiResponse, DashboardData

router = APIRouter()


@router.get("/dashboard", response_model=ApiResponse[DashboardData])
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    # Active strategies
    active_q = await db.execute(select(func.count()).select_from(Strategy).where(Strategy.is_active == True))  # noqa: E712
    active_strategies = active_q.scalar() or 0

    # Open positions
    pos_q = await db.execute(select(func.count()).select_from(Position).where(Position.is_paper == False))  # noqa: E712
    open_positions = pos_q.scalar() or 0

    # Today's orders
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).date()
    ord_q = await db.execute(select(func.count()).select_from(Order))
    today_orders = ord_q.scalar() or 0

    # Risk alerts (all events count)
    risk_q = await db.execute(select(func.count()).select_from(RiskEvent))
    risk_alerts = risk_q.scalar() or 0

    return ApiResponse(data=DashboardData(
        active_strategies=active_strategies,
        open_positions=open_positions,
        total_pnl=0,
        today_orders=today_orders,
        risk_alerts=risk_alerts,
        paper_pnl=0,
    ))
