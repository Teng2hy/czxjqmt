"""Orders API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Order
from app.schemas import ApiResponse, OrderOut, PaginatedResponse

router = APIRouter()


@router.get("/orders", response_model=ApiResponse[PaginatedResponse[OrderOut]])
async def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size
    q = select(Order)
    count_q = select(func.count()).select_from(Order)

    if status:
        q = q.where(Order.status == status)
        count_q = count_q.where(Order.status == status)

    total_q = await db.execute(count_q)
    total = total_q.scalar() or 0

    result = await db.execute(q.order_by(Order.created_at.desc()).offset(offset).limit(page_size))
    orders = result.scalars().all()

    return ApiResponse(data=PaginatedResponse(
        data=[OrderOut.model_validate(o) for o in orders],
        total=total, page=page, page_size=page_size,
    ))
