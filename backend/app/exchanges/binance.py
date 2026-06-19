"""Binance exchange adapter via ccxt.

Supports:
- Spot trading (read-only by default)
- USDT-M perpetual futures (read-only by default)
- TestNet mode
- Unified error handling with ccxt error mapping
"""
from __future__ import annotations

import logging
from typing import Any

import ccxt.async_support as ccxt_async

from app.exchanges import ExchangeAdapter, register_adapter

logger = logging.getLogger(__name__)


@register_adapter("binance")
class BinanceAdapter(ExchangeAdapter):
    """Binance adapter — wraps ccxt binance implementation.

    Default mode is read-only (market data only). To enable trading,
    set live_trading=True and provide valid API credentials.
    """

    def _create_exchange(self) -> ccxt_async.Exchange:
        config: dict = {
            "apiKey": self.api_key or "",
            "secret": self.api_secret or "",
            "enableRateLimit": True,
            "options": {
                "defaultType": "spot",
                "adjustForTimeDifference": True,
            },
        }
        if self.testnet:
            config["sandbox"] = True
        return ccxt_async.binance(config)

    # ------------------------------------------------------------------
    # Market data (read-only)
    # ------------------------------------------------------------------

    async def fetch_ticker(
        self,
        symbol: str,
        *,
        market_type: str = "spot",
    ) -> dict[str, Any]:
        """Fetch latest ticker for symbol."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        return dict(await ex.fetch_ticker(symbol))

    async def fetch_klines(
        self,
        symbol: str,
        timeframe: str = "1h",
        since: int | None = None,
        limit: int = 500,
        *,
        market_type: str = "spot",
    ) -> list[list]:
        """Fetch OHLCV klines."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        ohlcv = await ex.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
        return ohlcv

    async def fetch_order_book(
        self,
        symbol: str,
        limit: int = 20,
        *,
        market_type: str = "spot",
    ) -> dict[str, Any]:
        """Fetch order book (depth)."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        ob = await ex.fetch_order_book(symbol, limit=limit)
        return dict(ob)

    async def fetch_markets(
        self,
        *,
        market_type: str = "spot",
    ) -> list[dict[str, Any]]:
        """Fetch all available markets."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        await ex.load_markets()
        return [dict(m) for m in ex.markets.values()]

    # ------------------------------------------------------------------
    # Account data (requires API key)
    # ------------------------------------------------------------------

    async def fetch_balance(
        self,
        *,
        market_type: str = "spot",
    ) -> dict[str, Any]:
        """Fetch account balance."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        balance = await ex.fetch_balance()
        return dict(balance)

    async def fetch_positions(
        self,
        symbols: list[str] | None = None,
        *,
        market_type: str = "futures",
    ) -> list[dict[str, Any]]:
        """Fetch futures positions."""
        ex = self._ensure_exchange()
        if hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        positions = await ex.fetch_positions(symbols)
        return [dict(p) for p in positions]

    async def fetch_open_orders(
        self, symbol: str | None = None
    ) -> list[dict[str, Any]]:
        """Fetch open orders."""
        ex = self._ensure_exchange()
        orders = await ex.fetch_open_orders(symbol)
        return [dict(o) for o in orders]

    async def fetch_my_trades(
        self,
        symbol: str,
        since: int | None = None,
        limit: int = 50,
        *,
        market_type: str = "spot",
    ) -> list[dict[str, Any]]:
        """Fetch recent trades."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        trades = await ex.fetch_my_trades(symbol, since=since, limit=limit)
        return [dict(t) for t in trades]

    async def fetch_trading_fees(
        self,
        symbol: str | None = None,
    ) -> dict[str, Any]:
        """Fetch trading fees."""
        ex = self._ensure_exchange()
        try:
            fees = await ex.fetch_trading_fees()
            if symbol and isinstance(fees, dict):
                return dict(fees.get(symbol, fees))
            return dict(fees) if isinstance(fees, dict) else {}
        except ccxt_async.NotSupported:
            # Binance may not support fetch_trading_fees in some modes
            return {}

    # ------------------------------------------------------------------
    # Trading (requires API key with trading permission)
    # ------------------------------------------------------------------

    async def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
        *,
        market_type: str = "spot",
        params: dict | None = None,
    ) -> dict[str, Any]:
        """Create an order on Binance."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        order_params = params or {}
        order = await ex.create_order(
            symbol, order_type, side, quantity, price, order_params
        )
        logger.info(
            "Binance: Created %s %s order for %s: qty=%.8f price=%s",
            side, order_type, symbol, quantity, price,
        )
        return dict(order)

    async def cancel_order(self, order_id: str, symbol: str) -> dict[str, Any]:
        """Cancel an order."""
        ex = self._ensure_exchange()
        try:
            order = await ex.cancel_order(order_id, symbol)
            logger.info("Binance: Cancelled order %s on %s", order_id, symbol)
            return dict(order)
        except ccxt_async.OrderNotFound:
            logger.warning("Binance: Order %s not found when cancelling", order_id)
            return {"id": order_id, "status": "not_found"}
        except Exception as e:
            logger.error("Binance: Failed to cancel order %s: %s", order_id, e)
            raise

    async def fetch_order(self, order_id: str, symbol: str) -> dict[str, Any]:
        """Fetch order status."""
        ex = self._ensure_exchange()
        order = await ex.fetch_order(order_id, symbol)
        return dict(order)

    async def set_leverage(
        self,
        symbol: str,
        leverage: int,
        *,
        market_type: str = "swap",
    ) -> dict[str, Any]:
        """Set leverage for a futures symbol."""
        ex = self._ensure_exchange()
        if hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        try:
            result = await ex.set_leverage(leverage, symbol)
            logger.info("Binance: Set leverage for %s to %dx", symbol, leverage)
            return dict(result) if result else {"symbol": symbol, "leverage": leverage}
        except Exception as e:
            logger.error("Binance: Failed to set leverage for %s: %s", symbol, e)
            raise

    async def close_position(
        self,
        symbol: str,
        side: str,
        quantity: float,
        *,
        market_type: str = "swap",
    ) -> dict[str, Any]:
        """Close a futures position with reduce-only order."""
        close_side = "sell" if side == "long" else "buy"
        return await self.create_order(
            symbol, close_side, "market", quantity,
            market_type=market_type,
            params={"reduceOnly": True},
        )
