"""Positions API."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Position
from app.schemas import ApiResponse, PositionOut

router = APIRouter()


@router.get("/positions", response_model=ApiResponse[list[PositionOut]])
async def list_positions(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Position).order_by(Position.opened_at.desc())
    )
    positions = result.scalars().all()
    return ApiResponse(data=[PositionOut.model_validate(p) for p in positions])
