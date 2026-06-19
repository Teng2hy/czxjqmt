"""跨交易所套利 API"""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas.common import ApiResponse
from app.services.arbitrage import (
    compare_tickers, compute_spreads, find_arbitrage_opportunities,
    get_spread_history, get_arbitrage_stats,
)

router = APIRouter(prefix="/arbitrage", tags=["Arbitrage"])


@router.get("/compare")
async def compare_prices(
    symbols: str = Query("BTC/USDT,ETH/USDT", description="逗号分隔的交易对"),
    exchanges: str = Query("gate,binance", description="逗号分隔的交易所"),
):
    """多交易所行情实时对比"""
    sym_list = [s.strip() for s in symbols.split(",") if s.strip()]
    ex_list = [e.strip() for e in exchanges.split(",") if e.strip()]
    comparison = await compare_tickers(sym_list, ex_list)
    spreads = compute_spreads(comparison)
    return ApiResponse(data={"comparison": comparison, "spreads": spreads})


@router.get("/opportunities")
async def find_opportunities(
    min_spread_pct: float = Query(0.1, description="最小价差百分比"),
    symbols: str = Query("BTC/USDT,ETH/USDT"),
    exchanges: str = Query("gate,binance"),
):
    """发现套利机会"""
    sym_list = [s.strip() for s in symbols.split(",") if s.strip()]
    ex_list = [e.strip() for e in exchanges.split(",") if e.strip()]
    comparison = await compare_tickers(sym_list, ex_list)
    spreads = compute_spreads(comparison)
    opportunities = find_arbitrage_opportunities(spreads, min_spread_pct)
    return ApiResponse(data=opportunities)


@router.get("/spread-history")
async def spread_history(
    symbol: str | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    """价差历史数据"""
    data = get_spread_history(symbol, limit)
    return ApiResponse(data=data)


@router.get("/stats")
async def stats():
    """套利统计"""
    return ApiResponse(data=get_arbitrage_stats())
