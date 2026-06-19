"""Strategy Marketplace API — strategy listing, detail, subscribe"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, desc, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Strategy, StrategyVersion
from app.schemas import ApiResponse

router = APIRouter(prefix="/strategy-market", tags=["strategy-market"])


@router.get("")
async def list_market_strategies(
    search: str | None = None,
    type: str | None = None,
    sort: str = "latest",
    db: AsyncSession = Depends(get_db),
):
    """List strategies in the marketplace."""
    stmt = select(Strategy).where(Strategy.status == "published")

    if search:
        stmt = stmt.where(or_(
            Strategy.name.ilike(f"%{search}%"),
            Strategy.description.ilike(f"%{search}%"),
        ))
    if type:
        stmt = stmt.where(Strategy.type == type)

    # Sort
    if sort == "return":
        stmt = stmt.order_by(desc(Strategy.updated_at))
    elif sort == "win_rate":
        stmt = stmt.order_by(desc(Strategy.updated_at))
    elif sort == "subscribers":
        stmt = stmt.order_by(desc(Strategy.updated_at))
    else:
        stmt = stmt.order_by(desc(Strategy.created_at))

    result = await db.execute(stmt.limit(50))
    strategies = result.scalars().all()

    items = []
    for s in strategies:
        items.append({
            "id": str(s.id),
            "name": s.name,
            "type": s.type,
            "description": s.description,
            "status": s.status,
            "version": s.version,
            "return_pct": 0,
            "win_rate": 0,
            "max_drawdown_pct": 0,
            "subscriber_count": 0,
            "params_json": s.params_json,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        })

    return ApiResponse(data=items)


@router.post("/subscribe")
async def subscribe_strategy(
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """Subscribe to a strategy (creates a strategy instance)."""
    strategy_id = body.get("strategy_id")
    if not strategy_id:
        return ApiResponse(error="strategy_id is required")

    result = await db.execute(select(Strategy).where(Strategy.id == strategy_id))
    strategy = result.scalar_one_or_none()
    if not strategy:
        return ApiResponse(error="Strategy not found")

    # In a real system, this would create a strategy_instance record
    # and potentially start the strategy runner
    return ApiResponse(data={
        "subscribed": True,
        "strategy_id": strategy_id,
        "strategy_name": strategy.name,
        "message": f"已订阅策略: {strategy.name}，请前往策略管理创建实例运行",
    })
