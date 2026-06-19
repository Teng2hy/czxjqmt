"""信号复制跟随 API"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models.copy_trade import SignalSource, SignalFollower, SignalLog
from app.schemas.common import ApiResponse
from app.services.copy_trade import copy_trade_service

router = APIRouter(prefix="/copy-trade", tags=["CopyTrade"])


# ─── 信号源管理 ────────────────────────────────────────────

@router.get("/sources")
async def list_sources(
    visibility: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """信号源列表"""
    items, total = await copy_trade_service.list_sources(db, visibility, limit, offset)
    return ApiResponse(data={
        "data": [
            {
                "id": s.id,
                "name": s.name,
                "description": s.description,
                "visibility": s.visibility,
                "total_signals": s.total_signals,
                "win_signals": s.win_signals,
                "win_rate": round(s.win_signals / s.total_signals * 100, 2) if s.total_signals > 0 else 0,
                "total_return_pct": s.total_return_pct,
                "subscribers_count": s.subscribers_count,
                "is_active": s.is_active,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in items
        ],
        "total": total,
    })


@router.post("/sources")
async def create_source(
    data: dict,
    db: AsyncSession = Depends(get_db),
):
    """创建信号源"""
    source = await copy_trade_service.create_source(db, data)
    return ApiResponse(data={"id": source.id, "name": source.name})


@router.get("/sources/{source_id}")
async def get_source(
    source_id: str,
    db: AsyncSession = Depends(get_db),
):
    """信号源详情+绩效统计"""
    stats = await copy_trade_service.get_source_stats(db, source_id)
    if not stats:
        return ApiResponse(error="信号源不存在")
    return ApiResponse(data=stats)


@router.patch("/sources/{source_id}")
async def update_source(
    source_id: str,
    data: dict,
    db: AsyncSession = Depends(get_db),
):
    """更新信号源"""
    source = await copy_trade_service.update_source(db, source_id, data)
    if not source:
        return ApiResponse(error="信号源不存在")
    return ApiResponse(data={"id": source.id})


@router.delete("/sources/{source_id}")
async def deactivate_source(
    source_id: str,
    db: AsyncSession = Depends(get_db),
):
    """停用信号源"""
    source = await copy_trade_service.update_source(db, source_id, {"is_active": False})
    if not source:
        return ApiResponse(error="信号源不存在")
    return ApiResponse(data={"id": source.id, "is_active": False})


# ─── 信号跟随 ──────────────────────────────────────────────

@router.post("/follow")
async def follow_source(
    data: dict,
    db: AsyncSession = Depends(get_db),
):
    """跟随信号源"""
    try:
        follower = await copy_trade_service.add_follower(db, data)
        return ApiResponse(data={
            "id": follower.id,
            "source_id": follower.source_id,
            "follow_mode": follower.follow_mode,
            "follow_value": follower.follow_value,
        })
    except ValueError as e:
        return ApiResponse(error=str(e))


@router.delete("/follow/{follower_id}")
async def unfollow_source(
    follower_id: str,
    db: AsyncSession = Depends(get_db),
):
    """取消跟随"""
    ok = await copy_trade_service.remove_follower(db, follower_id)
    return ApiResponse(data={"success": ok})


@router.get("/my-follows")
async def my_follows(
    account_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """我的跟随列表"""
    follows = await copy_trade_service.list_my_follows(db, account_id)
    return ApiResponse(data=[
        {
            "id": f.id,
            "source_id": f.source_id,
            "follow_mode": f.follow_mode,
            "follow_value": f.follow_value,
            "max_single_amount": f.max_single_amount,
            "max_daily_follows": f.max_daily_follows,
            "sync_sl_tp": f.sync_sl_tp,
            "total_followed": f.total_followed,
            "is_active": f.is_active,
        }
        for f in follows
    ])


@router.get("/sources/{source_id}/followers")
async def source_followers(
    source_id: str,
    db: AsyncSession = Depends(get_db),
):
    """信号源的跟随者列表"""
    followers = await copy_trade_service.list_followers(db, source_id)
    return ApiResponse(data=[
        {
            "id": f.id,
            "account_id": f.account_id,
            "follow_mode": f.follow_mode,
            "follow_value": f.follow_value,
            "total_followed": f.total_followed,
            "is_active": f.is_active,
            "created_at": f.created_at.isoformat() if f.created_at else None,
        }
        for f in followers
    ])


# ─── 信号日志 ──────────────────────────────────────────────

@router.get("/signals")
async def signal_logs(
    source_id: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """信号日志"""
    from sqlalchemy import select, func
    q = select(SignalLog)
    if source_id:
        q = q.where(SignalLog.source_id == source_id)
    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar() or 0
    q = q.order_by(SignalLog.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(q)
    items = list(result.scalars().all())
    return ApiResponse(data={
        "data": [
            {
                "id": s.id,
                "source_id": s.source_id,
                "symbol": s.symbol,
                "side": s.side,
                "order_type": s.order_type,
                "quantity": s.quantity,
                "price": s.price,
                "stop_loss": s.stop_loss,
                "take_profit": s.take_profit,
                "follower_count": s.follower_count,
                "success_count": s.success_count,
                "fail_count": s.fail_count,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in items
        ],
        "total": total,
    })


# ─── 信号广场 ──────────────────────────────────────────────

@router.get("/square")
async def signal_square(
    sort: str = Query("return", regex="^(return|win_rate|subscribers|latest)$"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """信号广场 — 公开信号源排行"""
    items, total = await copy_trade_service.get_signal_square(db, sort, limit, offset)
    return ApiResponse(data={"data": items, "total": total})
