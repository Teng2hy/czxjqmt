"""WebSocket market data API endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas.common import ApiResponse

router = APIRouter(prefix="/market/ws", tags=["market-websocket"])


@router.get("/status")
async def ws_status() -> ApiResponse:
    """Get WebSocket connection status and active subscriptions."""
    from app.services.ws_market import get_ws_service

    svc = get_ws_service()
    status = {
        "state": svc.state.value,
        "is_connected": svc.is_connected,
        "subscribed_symbols": list(svc.get_all_tickers().keys()),
    }
    return ApiResponse(data=status)


@router.post("/subscribe")
async def subscribe_symbol(
    symbol: str = Query(..., description="Symbol to subscribe, e.g. BTC/USDT"),
    channels: str = Query("ticker", description="Comma-separated channels: ticker,kline,trade"),
) -> ApiResponse:
    """Subscribe to real-time market data for a symbol."""
    from app.services.ws_market import get_ws_service

    svc = get_ws_service()
    # Start service if not running
    if not svc.is_connected:
        await svc.start()

    channel_list = [c.strip() for c in channels.split(",") if c.strip()]
    for ch in channel_list:
        if ch == "ticker":
            await svc.subscribe_ticker(symbol)

    return ApiResponse(data={"symbol": symbol, "channels": channel_list, "subscribed": True})


@router.post("/unsubscribe")
async def unsubscribe_symbol(
    symbol: str = Query(..., description="Symbol to unsubscribe"),
    channels: str = Query("ticker", description="Comma-separated channels"),
) -> ApiResponse:
    """Unsubscribe from real-time market data for a symbol."""
    from app.services.ws_market import get_ws_service

    svc = get_ws_service()
    channel_list = [c.strip() for c in channels.split(",") if c.strip()]
    for ch in channel_list:
        if ch == "ticker":
            await svc.unsubscribe_ticker(symbol)

    return ApiResponse(data={"symbol": symbol, "channels": channel_list, "unsubscribed": True})


@router.get("/ticker-cache")
async def ticker_cache(
    symbol: str | None = Query(None, description="Specific symbol or all cached tickers"),
) -> ApiResponse:
    """Get cached ticker data from WebSocket subscriptions."""
    from app.services.ws_market import get_ws_service

    svc = get_ws_service()
    if symbol:
        data = svc.get_ticker(symbol)
        if data:
            return ApiResponse(data={"symbol": data.symbol, "last_price": data.last_price, "volume": data.volume})
        return ApiResponse(data=None, error="No cached data for this symbol")
    else:
        tickers = svc.get_all_tickers()
        result = {s: {"symbol": t.symbol, "last_price": t.last_price, "volume": t.volume} for s, t in tickers.items()}
        return ApiResponse(data=result)
