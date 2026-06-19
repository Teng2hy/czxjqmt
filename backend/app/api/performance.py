"""Performance & Fund Management API routes.

Provides:
  - Portfolio performance metrics
  - Strategy contribution analysis
  - Account fund overview
  - Fund flow records
  - Position detail with PnL
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas import ApiResponse
from app.services.performance import PerformanceService

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/performance/portfolio", response_model=ApiResponse[dict])
async def get_portfolio_performance(
    account_id: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Get portfolio performance metrics: returns, risk, trade stats."""
    svc = PerformanceService(db)

    sd = None
    ed = None
    if start_date:
        try:
            sd = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start_date format")
    if end_date:
        try:
            ed = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end_date format")

    data = await svc.get_portfolio_performance(account_id=account_id, start_date=sd, end_date=ed)
    return ApiResponse(data=data)


@router.get("/performance/strategy-contribution", response_model=ApiResponse[list])
async def get_strategy_contribution(
    account_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Get per-strategy contribution analysis."""
    svc = PerformanceService(db)
    data = await svc.get_strategy_contribution(account_id=account_id)
    return ApiResponse(data=data)


@router.get("/fund/overview/{account_id}", response_model=ApiResponse[dict])
async def get_account_fund_overview(
    account_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get account financial overview."""
    svc = PerformanceService(db)
    data = await svc.get_account_overview(account_id)
    if "error" in data:
        raise HTTPException(status_code=404, detail=data["error"])
    return ApiResponse(data=data)


@router.get("/fund/flow", response_model=ApiResponse[dict])
async def get_fund_flow(
    account_id: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Get fund flow records (paginated)."""
    svc = PerformanceService(db)

    sd = None
    ed = None
    if start_date:
        try:
            sd = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start_date format")
    if end_date:
        try:
            ed = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end_date format")

    data = await svc.get_fund_flow(
        account_id=account_id, start_date=sd, end_date=ed,
        page=page, page_size=page_size,
    )
    return ApiResponse(data=data)


@router.get("/fund/positions/{account_id}", response_model=ApiResponse[list])
async def get_position_detail(
    account_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get detailed position information with PnL."""
    svc = PerformanceService(db)
    data = await svc.get_position_detail(account_id)
    return ApiResponse(data=data)


# ------------------------------------------------------------------
# Live Trading Control
# ------------------------------------------------------------------

@router.post("/live/enable", response_model=ApiResponse[dict])
async def enable_live_trading(
    account_id: str,
    user_confirmed: bool = False,
    confirmation_code: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Enable live trading for an account (requires confirmation)."""
    from app.services.live_guard import live_guard, LiveTradingError

    try:
        result = await live_guard.enable_live_trading(
            db, account_id,
            user_confirmed=user_confirmed,
            confirmation_code=confirmation_code,
        )
        await db.commit()
        return ApiResponse(data=result)
    except LiveTradingError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/live/disable", response_model=ApiResponse[dict])
async def disable_live_trading(
    account_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Disable live trading (revert to testnet mode)."""
    from app.models.account import Account

    account = await db.get(Account, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="账户不存在")

    account.mode = "testnet"
    await db.commit()

    return ApiResponse(data={
        "account_id": account_id,
        "mode": "testnet",
        "message": "已切换回模拟盘模式",
    })


@router.get("/live/checklist/{account_id}", response_model=ApiResponse[dict])
async def get_live_checklist(
    account_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the checklist for enabling live trading."""
    from app.services.live_guard import live_guard

    result = await live_guard.check_prerequisites(db, account_id)
    return ApiResponse(data=result)


@router.post("/live/emergency-stop", response_model=ApiResponse[dict])
async def emergency_stop(
    account_id: str | None = None,
    cancel_orders: bool = False,
    close_positions: bool = False,
    user_confirmed: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """Emergency stop: pause all trading, optionally cancel orders and close positions."""
    from app.services.live_guard import live_guard

    result = await live_guard.emergency_stop_all(
        db, account_id,
        cancel_orders=cancel_orders,
        close_positions=close_positions,
        user_confirmed=user_confirmed,
    )
    await db.commit()
    return ApiResponse(data=result)


# ------------------------------------------------------------------
# Strategy Instance Management
# ------------------------------------------------------------------

@router.post("/strategy-instances", response_model=ApiResponse[dict], status_code=201)
async def create_strategy_instance(
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """Create a strategy instance (binds template + params + exchange + symbol)."""
    from app.models.strategy import Strategy

    strategy = Strategy(
        name=body.get("name", "New Strategy"),
        description=body.get("description"),
        type=body.get("type", "custom"),
        params_json=body.get("params", {}),
        account_id=body.get("account_id"),
        is_active=False,
        status="draft",
    )
    db.add(strategy)
    await db.flush()

    return ApiResponse(data={
        "id": str(strategy.id),
        "name": strategy.name,
        "type": strategy.type,
        "status": strategy.status,
        "message": "策略实例已创建",
    })


@router.post("/strategy-instances/{strategy_id}/start", response_model=ApiResponse[dict])
async def start_strategy(
    strategy_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Start a strategy instance."""
    from app.models.strategy import Strategy

    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    if strategy.is_active and strategy.status == "running":
        raise HTTPException(status_code=400, detail="策略已在运行中")

    strategy.is_active = True
    strategy.status = "running"
    await db.commit()

    return ApiResponse(data={
        "id": str(strategy.id),
        "status": "running",
        "is_active": True,
        "message": "策略已启动",
    })


@router.post("/strategy-instances/{strategy_id}/pause", response_model=ApiResponse[dict])
async def pause_strategy(
    strategy_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Pause a strategy instance."""
    from app.models.strategy import Strategy

    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy.is_active = False
    strategy.status = "paused"
    await db.commit()

    return ApiResponse(data={
        "id": str(strategy.id),
        "status": "paused",
        "is_active": False,
        "message": "策略已暂停",
    })


@router.post("/strategy-instances/{strategy_id}/stop", response_model=ApiResponse[dict])
async def stop_strategy(
    strategy_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Stop a strategy instance."""
    from app.models.strategy import Strategy

    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy.is_active = False
    strategy.status = "stopped"
    await db.commit()

    return ApiResponse(data={
        "id": str(strategy.id),
        "status": "stopped",
        "is_active": False,
        "message": "策略已停止",
    })


@router.patch("/strategy-instances/{strategy_id}/params", response_model=ApiResponse[dict])
async def update_strategy_params(
    strategy_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """Update strategy parameters (creates a version snapshot)."""
    from app.models.strategy import Strategy, StrategyVersion

    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    # Create version snapshot of current params
    if strategy.params_json:
        version = StrategyVersion(
            strategy_id=strategy.id,
            version=strategy.version,
            params_json=strategy.params_json,
            change_note="参数修改前快照",
            status="archived",
        )
        db.add(version)

    # Update params
    new_params = body.get("params", {})
    strategy.params_json = new_params
    strategy.version = (strategy.version or 0) + 1
    await db.commit()

    return ApiResponse(data={
        "id": str(strategy.id),
        "version": strategy.version,
        "params_json": strategy.params_json,
        "message": "策略参数已更新",
    })
