"""OKX 交易所适配器 — 现货 + USDT永续 + 统一账户"""
from __future__ import annotations

import logging
from typing import Any

import ccxt.async_support as ccxt

from app.exchanges import ExchangeAdapter, register_adapter

logger = logging.getLogger(__name__)


@register_adapter("okx")
class OKXAdapter(ExchangeAdapter):
    """OKX 交易所适配器"""

    EXCHANGE_NAME = "okx"
    SUPPORTS_SPOT = True
    SUPPORTS_SWAP = True
    SUPPORTS_TESTNET = True

    def _create_exchange(self) -> ccxt.Exchange:
        config: dict = {
            "apiKey": self.api_key or "",
            "secret": self.api_secret or "",
            "password": "",  # OKX needs passphrase — set via get_adapter_with_creds
            "enableRateLimit": True,
            "options": {"defaultType": "swap"},
        }
        if self.testnet:
            config["sandbox"] = True
        return ccxt.okx(config)

    async def _ensure_markets(self):
        ex = self._ensure_exchange()
        if not ex.markets:
            await ex.load_markets()

    def supports(self, capability: str) -> bool:
        caps = {"spot", "swap", "testnet", "fetch_ticker", "fetch_ohlcv",
                "fetch_balance", "create_order", "cancel_order", "fetch_order",
                "fetch_open_orders", "fetch_my_trades", "set_leverage"}
        return capability in caps

    # ─── 行情 ──────────────────────────────────────────

    async def fetch_ticker(self, symbol: str) -> dict:
        await self._ensure_markets()
        t = await self._ensure_exchange().fetch_ticker(symbol)
        return {
            "symbol": t.get("symbol"),
            "last": t.get("last"),
            "bid": t.get("bid"),
            "ask": t.get("ask"),
            "high": t.get("high"),
            "low": t.get("low"),
            "volume": t.get("baseVolume"),
            "change_pct": t.get("percentage"),
            "timestamp": t.get("timestamp"),
        }

    async def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 500, since: int | None = None) -> list:
        await self._ensure_markets()
        return await self._ensure_exchange().fetch_ohlcv(symbol, timeframe, since=since, limit=limit)

    async def fetch_order_book(self, symbol: str, limit: int = 20) -> dict:
        return await self._ensure_exchange().fetch_order_book(symbol, limit)

    # ─── 账户 ──────────────────────────────────────────

    async def fetch_balance(self) -> dict:
        b = await self._ensure_exchange().fetch_balance()
        return {
            "total": b.get("total", {}),
            "free": b.get("free", {}),
            "used": b.get("used", {}),
        }

    async def fetch_positions(self, symbols: list[str] | None = None) -> list[dict]:
        positions = await self._ensure_exchange().fetch_positions(symbols)
        return [
            {
                "symbol": p.get("symbol"),
                "side": p.get("side"),
                "contracts": p.get("contracts"),
                "contractSize": p.get("contractSize"),
                "entryPrice": p.get("entryPrice"),
                "unrealizedPnl": p.get("unrealizedPnl"),
                "leverage": p.get("leverage"),
                "liquidationPrice": p.get("liquidationPrice"),
            }
            for p in positions if p.get("contracts") and float(p["contracts"]) > 0
        ]

    # ─── 交易 ──────────────────────────────────────────

    async def place_order(self, symbol: str, side: str, order_type: str, amount: float,
                          price: float | None = None, params: dict | None = None) -> dict:
        params = params or {}
        order = await self._ensure_exchange().create_order(symbol, order_type, side, amount, price, params)
        return {
            "id": order.get("id"),
            "symbol": order.get("symbol"),
            "side": order.get("side"),
            "type": order.get("type"),
            "amount": order.get("amount"),
            "price": order.get("price"),
            "status": order.get("status"),
        }

    async def cancel_order(self, order_id: str, symbol: str) -> dict:
        order = await self._ensure_exchange().cancel_order(order_id, symbol)
        return {"id": order.get("id"), "status": order.get("status")}

    async def fetch_order(self, order_id: str, symbol: str) -> dict:
        return await self._ensure_exchange().fetch_order(order_id, symbol)

    async def fetch_open_orders(self, symbol: str | None = None) -> list[dict]:
        return await self._ensure_exchange().fetch_open_orders(symbol)

    async def fetch_my_trades(self, symbol: str | None = None, since: int | None = None, limit: int | None = None) -> list[dict]:
        return await self._ensure_exchange().fetch_my_trades(symbol, since=since, limit=limit)

    async def set_leverage(self, symbol: str, leverage: int) -> dict:
        result = await self._ensure_exchange().set_leverage(leverage, symbol, params={"mgnMode": "isolated"})
        return {"leverage": leverage, "symbol": symbol}

    # ─── 交易所信息 ──────────────────────────────────────

    async def fetch_exchange_info(self) -> dict:
        await self._ensure_markets()
        markets = []
        for sym, m in self._ensure_exchange().markets.items():
            markets.append({
                "symbol": sym,
                "base": m.get("base"),
                "quote": m.get("quote"),
                "type": m.get("type"),
                "spot": m.get("spot", False),
                "swap": m.get("swap", False),
                "active": m.get("active", False),
                "precision": {
                    "price": m.get("precision", {}).get("price"),
                    "amount": m.get("precision", {}).get("amount"),
                },
                "limits": {
                    "amount": {"min": m.get("limits", {}).get("amount", {}).get("min")},
                    "price": {"min": m.get("limits", {}).get("price", {}).get("min")},
                    "cost": {"min": m.get("limits", {}).get("cost", {}).get("min")},
                },
            })
        return {"exchange": "okx", "markets": markets}
