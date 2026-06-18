"""Market data API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Kline
from app.schemas import ApiResponse, KlineOut

router = APIRouter()


@router.get("/market", response_model=ApiResponse[list[KlineOut]])
async def get_klines(
    symbol: str = Query("BTC/USDT"),
    timeframe: str = Query("1h"),
    limit: int = Query(100, le=1000),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Kline)
        .where(Kline.symbol == symbol, Kline.timeframe == timeframe)
        .order_by(Kline.open_time.desc())
        .limit(limit)
    )
    klines = result.scalars().all()
    return ApiResponse(data=[KlineOut.model_validate(k) for k in klines])


@router.get("/market/ticker", response_model=ApiResponse[dict])
async def get_ticker(symbol: str = Query("BTC/USDT")):
    # In production, this would use the exchange adapter
    return ApiResponse(data={
        "symbol": symbol,
        "last": 0,
        "message": "Connect an exchange account to get live ticker data",
    })
