"""Positions API — list + sync from exchange."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Position
from app.schemas import ApiResponse, PositionOut
from app.services.position import sync_positions, sync_balance, sync_order_status

router = APIRouter()


@router.get("/positions", response_model=ApiResponse[list[PositionOut]])
async def list_positions(
    account_id: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List all positions, optionally filtered by account."""
    q = select(Position).order_by(Position.opened_at.desc())
    if account_id:
        q = q.where(Position.account_id == account_id)
    result = await db.execute(q)
    positions = result.scalars().all()
    return ApiResponse(data=[PositionOut.model_validate(p) for p in positions])


@router.post("/positions/sync", response_model=ApiResponse[list[dict]])
async def sync_account_positions(
    account_id: str = Query(..., description="Account ID to sync positions for"),
    db: AsyncSession = Depends(get_db),
):
    """Sync positions from exchange for an account."""
    try:
        result = await sync_positions(db, account_id)
        await db.commit()
        return ApiResponse(data=result)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"同步失败: {str(e)}")


@router.post("/positions/balance-sync", response_model=ApiResponse[dict])
async def sync_account_balance(
    account_id: str = Query(..., description="Account ID to sync balance for"),
    db: AsyncSession = Depends(get_db),
):
    """Sync balance from exchange for an account."""
    try:
        result = await sync_balance(db, account_id)
        await db.commit()
        return ApiResponse(data=result)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"余额同步失败: {str(e)}")


@router.post("/positions/order-sync", response_model=ApiResponse[list[dict]])
async def sync_account_orders(
    account_id: str = Query(..., description="Account ID to sync orders for"),
    db: AsyncSession = Depends(get_db),
):
    """Sync pending order statuses from exchange."""
    try:
        result = await sync_order_status(db, account_id)
        await db.commit()
        return ApiResponse(data=result)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"订单同步失败: {str(e)}")
