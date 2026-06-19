"""Market API routes — klines, ticker, exchange info, kline fetch tasks."""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.kline import Kline
from app.models.instrument import InstrumentRule
from app.schemas.kline import KlineOut, FetchKlinesRequest
from app.schemas.common import ApiResponse, PaginatedResponse
from app.services.market import MarketService
from app.services.symbol import SymbolMapper

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market", tags=["market"])


# ---------------------------------------------------------------------------
# GET /api/market/klines — historical klines
# ---------------------------------------------------------------------------
@router.get("/klines", response_model=ApiResponse)
async def get_klines(
    symbol: str = Query(..., description="Trading pair, e.g. BTC/USDT"),
    timeframe: str = Query("1h", description="Kline interval"),
    exchange_slug: str = Query("gate", description="Exchange slug"),
    market_type: str = Query("spot", description="spot or futures"),
    start_time: Optional[str] = Query(None, description="ISO start time"),
    end_time: Optional[str] = Query(None, description="ISO end time"),
    limit: int = Query(500, ge=1, le=1500),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Kline).where(
        Kline.exchange_slug == exchange_slug,
        Kline.symbol == symbol,
        Kline.timeframe == timeframe,
    )
    if start_time:
        stmt = stmt.where(Kline.open_time >= start_time)
    if end_time:
        stmt = stmt.where(Kline.open_time <= end_time)

    stmt = stmt.order_by(Kline.open_time.asc()).limit(limit)
    result = await db.execute(stmt)
    rows = result.scalars().all()

    return ApiResponse(data=[KlineOut.model_validate(r).model_dump() for r in rows])


# ---------------------------------------------------------------------------
# GET /api/market/ticker — latest ticker (from exchange or cache)
# ---------------------------------------------------------------------------
@router.get("/ticker", response_model=ApiResponse)
async def get_ticker(
    symbol: str = Query("BTC/USDT"),
    exchange_slug: str = Query("gate"),
):
    try:
        svc = MarketService(exchange_slug)
        ticker = await svc.get_ticker(symbol)
        await svc.close()
        return ApiResponse(data=ticker)
    except Exception as e:
        logger.error("Failed to get ticker: %s", e)
        return ApiResponse(success=False, error=str(e))


# ---------------------------------------------------------------------------
# POST /api/market/klines/fetch — trigger kline download
# ---------------------------------------------------------------------------
@router.post("/klines/fetch", response_model=ApiResponse)
async def fetch_klines(
    body: Optional[FetchKlinesRequest] = None,
    symbol: str = Query(None),
    timeframe: str = Query("1h"),
    exchange_slug: str = Query("gate"),
    market_type: str = Query("spot"),
    start_time: Optional[str] = Query(None),
    end_time: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    # Support both JSON body and query params (body takes precedence)
    if body:
        symbol = body.symbol
        timeframe = body.timeframe or timeframe
        exchange_slug = body.exchange_slug or exchange_slug
        market_type = body.market_type or market_type
        start_time = body.start_time or start_time
        end_time = body.end_time or end_time
    if not symbol:
        return ApiResponse(success=False, error="symbol is required")
    try:
        svc = MarketService(exchange_slug)
        count = await svc.fetch_and_store_klines(
            db=db,
            symbol=symbol,
            timeframe=timeframe,
            market_type=market_type,
            start_time=start_time,
            end_time=end_time,
        )
        await svc.close()
        return ApiResponse(data={"symbol": symbol, "timeframe": timeframe, "count": count})
    except Exception as e:
        logger.error("Failed to fetch klines: %s", e)
        return ApiResponse(success=False, error=str(e))


# ---------------------------------------------------------------------------
# GET /api/market/exchange-info — trading pair info (from instrument_rules)
# ---------------------------------------------------------------------------
@router.get("/exchange-info", response_model=ApiResponse)
async def get_exchange_info(
    exchange_slug: str = Query("gate"),
    symbol: Optional[str] = Query(None),
    market_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(InstrumentRule).where(InstrumentRule.exchange_slug == exchange_slug)
    if symbol:
        stmt = stmt.where(InstrumentRule.symbol == symbol)
    if market_type:
        stmt = stmt.where(InstrumentRule.market_type == market_type)

    result = await db.execute(stmt)
    rules = result.scalars().all()
    return ApiResponse(data=[
        {
            "symbol": r.symbol,
            "market_type": r.market_type,
            "price_precision": r.price_precision,
            "quantity_precision": r.quantity_precision,
            "price_tick": float(r.price_tick),
            "quantity_step": float(r.quantity_step),
            "min_quantity": float(r.min_quantity),
            "min_notional": float(r.min_notional),
            "max_leverage": r.max_leverage,
            "contract_size": float(r.contract_size),
        }
        for r in rules
    ])


# ---------------------------------------------------------------------------
# POST /api/market/sync-rules — sync instrument rules from exchange
# ---------------------------------------------------------------------------
@router.post("/sync-rules", response_model=ApiResponse)
async def sync_instrument_rules(
    exchange_slug: str = Query("gate"),
    market_type: str = Query("spot"),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = MarketService(exchange_slug)
        count = await svc.sync_instrument_rules(db=db, market_type=market_type)
        await svc.close()
        return ApiResponse(data={"exchange": exchange_slug, "market_type": market_type, "synced": count})
    except Exception as e:
        logger.error("Failed to sync instrument rules: %s", e)
        return ApiResponse(success=False, error=str(e))
