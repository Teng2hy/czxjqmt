"""Exchange adapter abstraction + Gate implementation."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

import ccxt.async_support as ccxt

logger = logging.getLogger(__name__)


class MarketType(str, Enum):
    SPOT = "spot"
    SWAP = "swap"  # USDT perpetual


@dataclass
class Ticker:
    symbol: str
    last: float
    bid: float
    ask: float
    high_24h: float
    low_24h: float
    volume_24h: float
    timestamp: datetime


@dataclass
class KlineData:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class OrderResult:
    id: str
    symbol: str
    side: str
    order_type: str
    quantity: float
    price: float | None
    filled_quantity: float
    avg_fill_price: float | None
    fee: float | None
    status: str
    timestamp: datetime


@dataclass
class BalanceInfo:
    total: dict[str, float] = field(default_factory=dict)
    free: dict[str, float] = field(default_factory=dict)
    used: dict[str, float] = field(default_factory=dict)


class ExchangeAdapter(ABC):
    """Unified exchange interface — strategies never see exchange internals."""

    @abstractmethod
    async def get_ticker(self, symbol: str, market_type: MarketType = MarketType.SPOT) -> Ticker: ...

    @abstractmethod
    async def get_klines(
        self, symbol: str, timeframe: str = "1h", limit: int = 100,
        market_type: MarketType = MarketType.SPOT,
    ) -> list[KlineData]: ...

    @abstractmethod
    async def place_order(
        self, symbol: str, side: str, order_type: str, quantity: float,
        price: float | None = None, market_type: MarketType = MarketType.SPOT,
    ) -> OrderResult: ...

    @abstractmethod
    async def cancel_order(self, order_id: str, symbol: str, market_type: MarketType = MarketType.SPOT) -> bool: ...

    @abstractmethod
    async def get_balance(self, market_type: MarketType = MarketType.SPOT) -> BalanceInfo: ...

    @abstractmethod
    async def get_positions(self, market_type: MarketType = MarketType.SWAP) -> list[dict]: ...

    @abstractmethod
    async def close(self) -> None: ...


class GateAdapter(ExchangeAdapter):
    """Gate.io adapter using ccxt."""

    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = True) -> None:
        self._exchange = ccxt.gate({
            "apiKey": api_key,
            "secret": api_secret,
            "sandbox": testnet,
            "enableRateLimit": True,
        })

    def _symbol_for_market(self, symbol: str, market_type: MarketType) -> str:
        if market_type == MarketType.SWAP:
            return symbol.replace("/", "_").replace("USDT", "USDT:USDT")
        return symbol

    async def get_ticker(self, symbol: str, market_type: MarketType = MarketType.SPOT) -> Ticker:
        sym = self._symbol_for_market(symbol, market_type)
        if market_type == MarketType.SWAP:
            t = await self._exchange.fetch_ticker(sym, params={"type": "swap"})
        else:
            t = await self._exchange.fetch_ticker(sym)
        return Ticker(
            symbol=symbol,
            last=t.get("last", 0),
            bid=t.get("bid", 0),
            ask=t.get("ask", 0),
            high_24h=t.get("high", 0),
            low_24h=t.get("low", 0),
            volume_24h=t.get("baseVolume", 0),
            timestamp=datetime.utcnow(),
        )

    async def get_klines(
        self, symbol: str, timeframe: str = "1h", limit: int = 100,
        market_type: MarketType = MarketType.SPOT,
    ) -> list[KlineData]:
        sym = self._symbol_for_market(symbol, market_type)
        params = {"type": "swap"} if market_type == MarketType.SWAP else {}
        ohlcv = await self._exchange.fetch_ohlcv(sym, timeframe, limit=limit, params=params)
        return [
            KlineData(
                timestamp=datetime.utcfromtimestamp(c[0] / 1000),
                open=c[1], high=c[2], low=c[3], close=c[4], volume=c[5],
            )
            for c in ohlcv
        ]

    async def place_order(
        self, symbol: str, side: str, order_type: str, quantity: float,
        price: float | None = None, market_type: MarketType = MarketType.SPOT,
    ) -> OrderResult:
        sym = self._symbol_for_market(symbol, market_type)
        params = {"type": "swap"} if market_type == MarketType.SWAP else {}
        if order_type == "market":
            result = await self._exchange.create_order(sym, "market", side, quantity, params=params)
        else:
            if price is None:
                raise ValueError("Limit order requires a price")
            result = await self._exchange.create_order(sym, "limit", side, quantity, price, params=params)
        return OrderResult(
            id=result["id"],
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            filled_quantity=result.get("filled", 0),
            avg_fill_price=result.get("average"),
            fee=result.get("fee", {}).get("cost"),
            status=result.get("status", "open"),
            timestamp=datetime.utcnow(),
        )

    async def cancel_order(self, order_id: str, symbol: str, market_type: MarketType = MarketType.SPOT) -> bool:
        sym = self._symbol_for_market(symbol, market_type)
        try:
            params = {"type": "swap"} if market_type == MarketType.SWAP else {}
            await self._exchange.cancel_order(order_id, sym, params=params)
            return True
        except Exception as e:
            logger.error(f"Cancel order failed: {e}")
            return False

    async def get_balance(self, market_type: MarketType = MarketType.SPOT) -> BalanceInfo:
        balance = await self._exchange.fetch_balance()
        return BalanceInfo(
            total=balance.get("total", {}),
            free=balance.get("free", {}),
            used=balance.get("used", {}),
        )

    async def get_positions(self, market_type: MarketType = MarketType.SWAP) -> list[dict]:
        if market_type == MarketType.SWAP:
            positions = await self._exchange.fetch_positions()
            return [p for p in positions if float(p.get("contracts", 0)) > 0]
        return []

    async def close(self) -> None:
        await self._exchange.close()


# Registry
_ADAPTERS: dict[str, type[ExchangeAdapter]] = {
    "gate": GateAdapter,
}


def get_adapter_class(slug: str) -> type[ExchangeAdapter]:
    cls = _ADAPTERS.get(slug)
    if cls is None:
        raise ValueError(f"Unknown exchange adapter: {slug}")
    return cls


def create_adapter(slug: str, **kwargs: Any) -> ExchangeAdapter:
    return get_adapter_class(slug)(**kwargs)
