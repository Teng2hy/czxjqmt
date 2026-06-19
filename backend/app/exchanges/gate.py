"""Gate.io exchange adapter via ccxt.

Supports:
- Spot trading
- USDT perpetual futures (swap)
- TestNet (sandbox) mode
- Leverage setting
- My trades fetch
"""
from __future__ import annotations

import logging
from typing import Any

import ccxt.async_support as ccxt_async

from app.exchanges import ExchangeAdapter, register_adapter

logger = logging.getLogger(__name__)


@register_adapter("gate")
class GateAdapter(ExchangeAdapter):
    """Gate.io adapter — wraps ccxt gate implementation."""

    def _create_exchange(self) -> ccxt_async.Exchange:
        config: dict = {
            "apiKey": self.api_key or "",
            "secret": self.api_secret or "",
            "enableRateLimit": True,
            "options": {
                "defaultType": "spot",
            },
        }
        if self.testnet:
            # Gate.io testnet support via sandbox mode
            config["sandbox"] = True
        return ccxt_async.gate(config)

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
            result = await ex.set_leverage(leverage, symbol, params={
                "leverage": leverage,
            })
            logger.info("Set leverage for %s to %dx", symbol, leverage)
            return dict(result) if result else {"symbol": symbol, "leverage": leverage}
        except Exception as e:
            logger.error("Failed to set leverage for %s: %s", symbol, e)
            raise

    async def fetch_my_trades(
        self,
        symbol: str,
        since: int | None = None,
        limit: int = 50,
        *,
        market_type: str = "spot",
    ) -> list[dict[str, Any]]:
        """Fetch recent trades for a symbol."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        trades = await ex.fetch_my_trades(symbol, since=since, limit=limit)
        return [dict(t) for t in trades]

    async def edit_order(
        self,
        order_id: str,
        symbol: str,
        *,
        price: float | None = None,
        quantity: float | None = None,
        market_type: str = "spot",
    ) -> dict[str, Any]:
        """Edit an existing order (change price/quantity)."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        order = await ex.edit_order(
            order_id, symbol, "limit",
            amount=quantity, price=price,
        )
        return dict(order)

    async def fetch_trading_fees(
        self,
        symbol: str | None = None,
    ) -> dict[str, Any]:
        """Fetch trading fees."""
        ex = self._ensure_exchange()
        fees = await ex.fetch_trading_fees()
        if symbol and isinstance(fees, dict):
            return dict(fees.get(symbol, fees))
        return dict(fees) if isinstance(fees, dict) else {}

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
        """Create an order on the exchange with market type support."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"

        # For futures market orders, use reduce_only param if needed
        order_params = params or {}

        order = await ex.create_order(
            symbol, order_type, side, quantity, price, order_params
        )
        logger.info(
            "Created %s %s order for %s: qty=%.8f price=%s -> exchange_id=%s",
            side, order_type, symbol, quantity, price, order.get("id"),
        )
        return dict(order)

    async def cancel_order(self, order_id: str, symbol: str) -> dict[str, Any]:
        """Cancel an order."""
        ex = self._ensure_exchange()
        try:
            order = await ex.cancel_order(order_id, symbol)
            logger.info("Cancelled order %s on %s", order_id, symbol)
            return dict(order)
        except ccxt_async.OrderNotFound:
            logger.warning("Order %s not found when cancelling", order_id)
            return {"id": order_id, "status": "not_found"}
        except Exception as e:
            logger.error("Failed to cancel order %s: %s", order_id, e)
            raise

    async def fetch_order(self, order_id: str, symbol: str) -> dict[str, Any]:
        """Fetch order status."""
        ex = self._ensure_exchange()
        order = await ex.fetch_order(order_id, symbol)
        return dict(order)

    async def fetch_open_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        """Fetch open orders."""
        ex = self._ensure_exchange()
        orders = await ex.fetch_open_orders(symbol)
        return [dict(o) for o in orders]

    async def fetch_closed_orders(
        self, symbol: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Fetch closed/canceled orders."""
        ex = self._ensure_exchange()
        try:
            orders = await ex.fetch_closed_orders(symbol, limit=limit)
            return [dict(o) for o in orders]
        except AttributeError:
            # Fallback: fetch all orders and filter
            orders = await ex.fetch_orders(symbol, limit=limit)
            return [dict(o) for o in orders if o.get("status") in ("closed", "canceled")]

    async def close_position(
        self,
        symbol: str,
        side: str,
        quantity: float,
        *,
        market_type: str = "swap",
    ) -> dict[str, Any]:
        """Close a futures position by placing a reduce-only order."""
        close_side = "sell" if side == "long" else "buy"
        return await self.create_order(
            symbol, close_side, "market", quantity,
            market_type=market_type,
            params={"reduceOnly": True},
        )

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
        return await ex.fetch_ticker(symbol)
