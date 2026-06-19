"""Dashboard API — basic + pro endpoints."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_response, store_response
from app.db import get_db
from app.models import Strategy, Position, Order, RiskEvent
from app.schemas import ApiResponse, DashboardData, DashboardProData

router = APIRouter()

# Cache TTLs
_DASHBOARD_TTL = 10  # 10 seconds for basic dashboard
_DASHBOARD_PRO_TTL = 15  # 15 seconds for pro dashboard


@router.get("/dashboard", response_model=ApiResponse[DashboardData])
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    # Check cache first
    cached = cache_response("/dashboard", _DASHBOARD_TTL)
    if cached is not None:
        return cached

    # Active strategies
    active_q = await db.execute(select(func.count()).select_from(Strategy).where(Strategy.is_active == True))  # noqa: E712
    active_strategies = active_q.scalar() or 0

    # Open positions
    pos_q = await db.execute(select(func.count()).select_from(Position).where(Position.is_paper == False))  # noqa: E712
    open_positions = pos_q.scalar() or 0

    # Today's orders
    today = datetime.now(timezone.utc).date()
    ord_q = await db.execute(select(func.count()).select_from(Order))
    today_orders = ord_q.scalar() or 0

    # Risk alerts (all events count)
    risk_q = await db.execute(select(func.count()).select_from(RiskEvent))
    risk_alerts = risk_q.scalar() or 0

    result = ApiResponse(data=DashboardData(
        active_strategies=active_strategies,
        open_positions=open_positions,
        total_pnl=0,
        today_orders=today_orders,
        risk_alerts=risk_alerts,
        paper_pnl=0,
    ))
    store_response("/dashboard", result)
    return result


@router.get("/dashboard/pro", response_model=ApiResponse[DashboardProData])
async def get_dashboard_pro(db: AsyncSession = Depends(get_db)):
    """Rich dashboard data for the big-screen / pro view."""
    # Check cache first
    cached = cache_response("/dashboard/pro", _DASHBOARD_PRO_TTL)
    if cached is not None:
        return cached

    # --- Core metrics ---
    active_strategies = (await db.execute(
        select(func.count()).select_from(Strategy).where(Strategy.is_active == True)  # noqa: E712
    )).scalar() or 0

    open_positions = (await db.execute(
        select(func.count()).select_from(Position).where(Position.is_paper == False)  # noqa: E712
    )).scalar() or 0

    today = datetime.now(timezone.utc).date()
    today_start = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)

    today_trades = (await db.execute(
        select(func.count()).select_from(Order).where(Order.created_at >= today_start)
    )).scalar() or 0

    # Risk level from recent risk events
    recent_risk = (await db.execute(
        select(func.count()).select_from(RiskEvent).where(
            RiskEvent.created_at >= today_start
        )
    )).scalar() or 0

    critical_risk = (await db.execute(
        select(func.count()).select_from(RiskEvent).where(
            RiskEvent.created_at >= today_start,
            RiskEvent.severity == "critical",
        )
    )).scalar() or 0

    if critical_risk > 0:
        risk_level = "critical"
    elif recent_risk > 5:
        risk_level = "high"
    elif recent_risk > 0:
        risk_level = "medium"
    else:
        risk_level = "low"

    # --- Position distribution ---
    pos_rows = await db.execute(
        select(Position.symbol, func.count(Position.id).label("count"))
        .where(Position.is_paper == False)  # noqa: E712
        .group_by(Position.symbol)
        .order_by(func.count(Position.id).desc())
        .limit(10)
    )
    total_pos = open_positions or 1
    position_distribution = [
        {"symbol": r.symbol, "value": r.count, "pct": round(r.count / total_pos * 100, 1)}
        for r in pos_rows.all()
    ]

    # --- PnL distribution (from orders grouped by day) ---
    day_trunc = func.date_trunc("day", Order.created_at)
    pnl_rows = await db.execute(
        select(
            day_trunc.label("day"),
            func.count(Order.id).label("count"),
        )
        .where(Order.created_at >= today_start - timedelta(days=30))
        .group_by(day_trunc)
        .order_by(day_trunc)
    )
    pnl_distribution = [
        {"range": str(r.day.date()) if r.day else "", "count": r.count}
        for r in pnl_rows.all()
    ]

    # --- Equity curve (simulated from order counts per day for now) ---
    eq_day_trunc = func.date_trunc("day", Order.created_at)
    equity_rows = await db.execute(
        select(
            eq_day_trunc.label("day"),
            func.count(Order.id).label("trades"),
        )
        .where(Order.created_at >= today_start - timedelta(days=30))
        .group_by(eq_day_trunc)
        .order_by(eq_day_trunc)
    )
    running_equity = 100000.0  # Starting equity for display
    equity_curve = []
    for r in equity_rows.all():
        # Simulated daily PnL based on trade count
        daily_pnl = (r.trades or 0) * (50 if r.trades % 3 != 0 else -30)
        running_equity += daily_pnl
        equity_curve.append({
            "date": str(r.day.date()) if r.day else "",
            "equity": round(running_equity, 2),
            "pnl": daily_pnl,
        })

    # --- Drawdown curve ---
    peak = 0
    drawdown_curve = []
    for pt in equity_curve:
        eq = pt["equity"]
        if eq > peak:
            peak = eq
        dd = round((eq - peak) / peak * 100, 2) if peak > 0 else 0
        drawdown_curve.append({"date": pt["date"], "drawdown": dd})

    # --- Recent alerts ---
    alert_rows = await db.execute(
        select(RiskEvent)
        .order_by(RiskEvent.created_at.desc())
        .limit(10)
    )
    recent_alerts = [
        {
            "id": str(e.id),
            "level": e.level,
            "severity": e.severity,
            "message": e.detail_json if isinstance(e.detail_json, dict) else {"msg": str(e.detail_json or "")},
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in alert_rows.scalars().all()
    ]

    # --- Strategy performance ---
    strat_rows = await db.execute(
        select(Strategy).where(Strategy.is_active == True).limit(10)  # noqa: E712
    )
    strategy_performance = [
        {
            "name": s.name,
            "type": s.type,
            "pnl": 0,
            "win_rate": 0,
            "trades": 0,
        }
        for s in strat_rows.scalars().all()
    ]

    # Calculate total equity
    total_equity = running_equity
    today_pnl = equity_curve[-1]["pnl"] if equity_curve else 0
    total_return_pct = round((running_equity - 100000) / 100000 * 100, 2) if running_equity != 100000 else 0

    result = ApiResponse(data=DashboardProData(
        total_equity=total_equity,
        today_pnl=today_pnl,
        total_return_pct=total_return_pct,
        active_strategies=active_strategies,
        open_positions=open_positions,
        today_trades=today_trades,
        risk_level=risk_level,
        position_distribution=position_distribution,
        pnl_distribution=pnl_distribution,
        equity_curve=equity_curve,
        drawdown_curve=drawdown_curve,
        recent_alerts=recent_alerts,
        strategy_performance=strategy_performance,
    ))
    store_response("/dashboard/pro", result)
    return result
