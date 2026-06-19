"""Exchange adapter abstraction layer.

Every exchange adapter must implement this interface so the strategy layer
never cares about exchange-specific details.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import ccxt.async_support as ccxt_async

# Adapter registry: slug → adapter class
_REGISTRY: dict[str, type[ExchangeAdapter]] = {}


def register_adapter(slug: str):
    """Decorator to register an adapter class under *slug*."""
    def wrapper(cls: type[ExchangeAdapter]):
        _REGISTRY[slug] = cls
        return cls
    return wrapper


def get_adapter(slug: str) -> ExchangeAdapter | None:
    """Instantiate an adapter for *slug* (no credentials)."""
    # Ensure adapters are imported (triggers registration)
    _ensure_adapters_loaded()
    cls = _REGISTRY.get(slug)
    return cls() if cls else None


def list_adapters() -> list[str]:
    """Return registered adapter slugs."""
    _ensure_adapters_loaded()
    return list(_REGISTRY.keys())


def get_adapter_with_creds(slug: str, api_key: str, api_secret: str,
                           *, testnet: bool = True) -> ExchangeAdapter | None:
    """Instantiate an adapter with credentials."""
    _ensure_adapters_loaded()
    cls = _REGISTRY.get(slug)
    return cls(api_key=api_key, api_secret=api_secret, testnet=testnet) if cls else None


_ADAPTERS_LOADED = False


def _ensure_adapters_loaded() -> None:
    """Import adapter modules to trigger @register_adapter decorators."""
    global _ADAPTERS_LOADED
    if _ADAPTERS_LOADED:
        return
    _ADAPTERS_LOADED = True
    from . import gate as _gate  # noqa: F401
    from . import okx as _okx  # noqa: F401
    from . import bybit as _bybit  # noqa: F401


@dataclass
class BalanceInfo:
    """Normalized balance snapshot."""
    total: dict[str, Decimal] = field(default_factory=dict)
    free: dict[str, Decimal] = field(default_factory=dict)
    used: dict[str, Decimal] = field(default_factory=dict)
    timestamp: int = 0


@dataclass
class PositionInfo:
    """Normalized position."""
    symbol: str = ""
    side: str = ""
    quantity: Decimal = Decimal("0")
    entry_price: Decimal = Decimal("0")
    mark_price: Decimal = Decimal("0")
    unrealized_pnl: Decimal = Decimal("0")
    leverage: int = 1
    liquidation_price: Decimal = Decimal("0")


class ExchangeAdapter(abc.ABC):
    """Abstract base for exchange adapters."""

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        *,
        testnet: bool = True,
    ):
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        self._exchange: ccxt_async.Exchange | None = None

    # ---- lifecycle ---------------------------------------------------------

    async def close(self):
        """Clean up resources (close ccxt exchange)."""
        if self._exchange is not None:
            await self._exchange.close()
            self._exchange = None

    # ---- abstract interface ------------------------------------------------

    @abc.abstractmethod
    def _create_exchange(self) -> ccxt_async.Exchange:
        """Create and return a configured ccxt exchange instance."""
        ...

    def _ensure_exchange(self) -> ccxt_async.Exchange:
        if self._exchange is None:
            self._exchange = self._create_exchange()
        return self._exchange

    # ---- public API --------------------------------------------------------

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1h",
        since: int | None = None,
        limit: int = 500,
        *,
        market_type: str = "spot",
    ) -> list[dict]:
        """Fetch OHLCV candle data.

        Returns:
            List of dicts with keys: timestamp, open, high, low, close, volume.
        """
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"

        raw = await ex.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
        return [
            {
                "timestamp": row[0],
                "open": row[1],
                "high": row[2],
                "low": row[3],
                "close": row[4],
                "volume": row[5],
            }
            for row in raw
        ]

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

    async def load_markets(self, *, market_type: str = "spot") -> dict[str, Any]:
        """Load exchange market info (symbols, precision, limits)."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        markets = await ex.load_markets()
        result = {}
        for sym, info in markets.items():
            result[sym] = {
                "id": info.get("id"),
                "symbol": info.get("symbol"),
                "base": info.get("base"),
                "quote": info.get("quote"),
                "active": info.get("active"),
                "type": info.get("type"),
                "spot": info.get("spot"),
                "future": info.get("future"),
                "swap": info.get("swap"),
                "precision": info.get("precision"),
                "limits": info.get("limits"),
            }
        return result

    async def fetch_balance(self) -> BalanceInfo:
        """Fetch account balance."""
        ex = self._ensure_exchange()
        raw = await ex.fetch_balance()
        return BalanceInfo(
            total={k: Decimal(str(v)) for k, v in (raw.get("total") or {}).items() if v},
            free={k: Decimal(str(v)) for k, v in (raw.get("free") or {}).items() if v},
            used={k: Decimal(str(v)) for k, v in (raw.get("used") or {}).items() if v},
            timestamp=raw.get("timestamp", 0) or 0,
        )

    async def fetch_positions(self, symbols: list[str] | None = None) -> list[PositionInfo]:
        """Fetch futures positions."""
        ex = self._ensure_exchange()
        if hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        raw = await ex.fetch_positions(symbols)
        return [
            PositionInfo(
                symbol=p.get("symbol", ""),
                side=p.get("side", ""),
                quantity=Decimal(str(p.get("contracts", 0) or 0)),
                entry_price=Decimal(str(p.get("entryPrice", 0) or 0)),
                mark_price=Decimal(str(p.get("markPrice", 0) or 0)),
                unrealized_pnl=Decimal(str(p.get("unrealizedPnl", 0) or 0)),
                leverage=int(p.get("leverage", 1) or 1),
                liquidation_price=Decimal(str(p.get("liquidationPrice", 0) or 0)),
            )
            for p in raw
        ]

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
        """Create an order on the exchange."""
        ex = self._ensure_exchange()
        if market_type == "futures" and hasattr(ex, "options"):
            ex.options["defaultType"] = "swap"
        order = await ex.create_order(
            symbol, order_type, side, quantity, price, params or {}
        )
        return dict(order)

    async def cancel_order(self, order_id: str, symbol: str) -> dict[str, Any]:
        """Cancel an order."""
        ex = self._ensure_exchange()
        order = await ex.cancel_order(order_id, symbol)
        return dict(order)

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
