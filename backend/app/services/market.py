"""Market data service — K-line download, ticker cache, exchange info.

Responsibilities:
1. Historical kline batch download with incremental update support
2. Real-time ticker caching (Redis or in-memory fallback)
3. Exchange market info (symbols, precision rules)
4. Instrument rule sync from exchange
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, func, and_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.kline import Kline
from app.models.instrument import InstrumentRule
from app.exchanges import get_adapter

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Timeframe mapping
# ---------------------------------------------------------------------------
VALID_TIMEFRAMES = [
    "1m", "3m", "5m", "15m", "30m",
    "1h", "2h", "4h", "6h", "12h", "1d",
]

TIMEFRAME_MS: dict[str, int] = {
    "1m": 60_000, "3m": 180_000, "5m": 300_000,
    "15m": 900_000, "30m": 1_800_000,
    "1h": 3_600_000, "2h": 7_200_000, "4h": 14_400_000,
    "6h": 21_600_000, "12h": 43_200_000, "1d": 86_400_000,
}

# In-memory ticker cache
_ticker_cache: dict[str, dict[str, Any]] = {}


class MarketService:
    """Service for market data operations. Wraps exchange adapter with DB storage."""

    def __init__(self, exchange_slug: str = "gate") -> None:
        self.exchange_slug = exchange_slug
        self._adapter = get_adapter(exchange_slug)
        if self._adapter is None:
            raise ValueError(f"Exchange adapter not found: {exchange_slug}")

    async def close(self) -> None:
        """Close the exchange adapter connection."""
        if self._adapter:
            await self._adapter.close()

    # -----------------------------------------------------------------------
    # K-line download
    # -----------------------------------------------------------------------
    async def fetch_and_store_klines(
        self,
        db: AsyncSession,
        symbol: str,
        timeframe: str,
        market_type: str = "spot",
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> int:
        """Download historical klines from exchange and store to DB.

        Returns the number of candles stored.
        """
        if timeframe not in VALID_TIMEFRAMES:
            raise ValueError(f"Invalid timeframe: {timeframe}. Valid: {VALID_TIMEFRAMES}")

        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

        # Parse ISO time strings to ms timestamps
        start_ts: int | None = None
        end_ts: int | None = None
        if start_time:
            start_ts = int(datetime.fromisoformat(start_time).timestamp() * 1000)
        if end_time:
            end_ts = int(datetime.fromisoformat(end_time).timestamp() * 1000)
        else:
            end_ts = now_ms

        # Auto-detect start from last stored kline (incremental update)
        if start_ts is None:
            last_kline = await db.execute(
                select(func.max(Kline.open_time)).where(
                    and_(
                        Kline.exchange_slug == self.exchange_slug,
                        Kline.symbol == symbol,
                        Kline.timeframe == timeframe,
                    )
                )
            )
            last_ts = last_kline.scalar()
            if last_ts is not None:
                start_ts = last_ts + TIMEFRAME_MS[timeframe]
                logger.info(
                    "Incremental kline fetch: %s %s %s from %s",
                    self.exchange_slug, symbol, timeframe,
                    datetime.fromtimestamp(start_ts / 1000, tz=timezone.utc).isoformat(),
                )
            else:
                # Default: fetch last 30 days for 1h+, last 7 days for <1h
                if TIMEFRAME_MS[timeframe] >= TIMEFRAME_MS["1h"]:
                    start_ts = now_ms - 30 * TIMEFRAME_MS["1d"]
                else:
                    start_ts = now_ms - 7 * TIMEFRAME_MS["1d"]
                logger.info(
                    "Initial kline fetch: %s %s %s",
                    self.exchange_slug, symbol, timeframe,
                )

        if start_ts >= end_ts:
            return 0

        # Fetch klines from exchange via ccxt
        all_candles: list[dict] = []
        cursor = start_ts
        limit = 1500

        while cursor < end_ts:
            try:
                candles = await self._adapter.fetch_ohlcv(
                    symbol=symbol,
                    timeframe=timeframe,
                    since=cursor,
                    limit=limit,
                    market_type=market_type,
                )
            except Exception as e:
                logger.error("Failed to fetch klines: %s %s %s: %s", self.exchange_slug, symbol, timeframe, e)
                break

            if not candles:
                break

            all_candles.extend(candles)
            last_ts_in_batch = candles[-1]["timestamp"]
            cursor = last_ts_in_batch + TIMEFRAME_MS[timeframe]

            if last_ts_in_batch >= end_ts:
                break
            if len(candles) < limit:
                break

        if not all_candles:
            return 0

        # Batch upsert into DB
        rows = []
        for c in all_candles:
            rows.append({
                "exchange_slug": self.exchange_slug,
                "symbol": symbol,
                "timeframe": timeframe,
                "open_time": c["timestamp"],
                "open": Decimal(str(c["open"])),
                "high": Decimal(str(c["high"])),
                "low": Decimal(str(c["low"])),
                "close": Decimal(str(c["close"])),
                "volume": Decimal(str(c["volume"])),
            })

        stmt = pg_insert(Kline).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=["exchange_slug", "symbol", "timeframe", "open_time"],
            set_={
                "open": stmt.excluded.open,
                "high": stmt.excluded.high,
                "low": stmt.excluded.low,
                "close": stmt.excluded.close,
                "volume": stmt.excluded.volume,
            },
        )
        await db.execute(stmt)
        await db.flush()

        logger.info("Stored %d klines for %s %s %s", len(rows), self.exchange_slug, symbol, timeframe)
        return len(rows)

    # -----------------------------------------------------------------------
    # Ticker
    # -----------------------------------------------------------------------
    async def get_ticker(self, symbol: str, market_type: str = "spot") -> dict[str, Any]:
        """Fetch latest ticker from exchange."""
        ticker = await self._adapter.fetch_ticker(symbol=symbol, market_type=market_type)
        cache_key = f"{self.exchange_slug}:{symbol}:{market_type}"
        _ticker_cache[cache_key] = ticker
        return ticker

    # -----------------------------------------------------------------------
    # Instrument rules sync
    # -----------------------------------------------------------------------
    async def sync_instrument_rules(
        self, db: AsyncSession, market_type: str = "spot"
    ) -> int:
        """Load markets from exchange and upsert instrument_rules table."""
        markets = await self._adapter.load_markets(market_type=market_type)
        if not markets:
            return 0

        count = 0
        for _sym, info in markets.items():
            if not info.get("active", True):
                continue

            # Extract precision/limits from ccxt market structure
            precision = info.get("precision", {})
            limits = info.get("limits", {})

            price_precision = precision.get("price", 8)
            quantity_precision = precision.get("amount", 8)
            price_tick = Decimal(str(10 ** (-price_precision))) if isinstance(price_precision, int) else Decimal(str(precision.get("price", "0.00000001")))
            quantity_step = Decimal(str(10 ** (-quantity_precision))) if isinstance(quantity_precision, int) else Decimal(str(precision.get("amount", "0.00000001")))

            amount_limits = limits.get("amount", {})
            cost_limits = limits.get("cost", {})
            leverage_limits = limits.get("leverage", {})

            row = {
                "exchange_slug": self.exchange_slug,
                "symbol": info.get("symbol", _sym),
                "market_type": market_type,
                "price_precision": price_precision if isinstance(price_precision, int) else 8,
                "quantity_precision": quantity_precision if isinstance(quantity_precision, int) else 8,
                "price_tick": price_tick,
                "quantity_step": quantity_step,
                "min_quantity": Decimal(str(amount_limits.get("min", 0))),
                "min_notional": Decimal(str(cost_limits.get("min", 0))),
                "max_quantity": Decimal(str(amount_limits.get("max", 999999999))),
                "max_leverage": int(leverage_limits.get("max", 1)),
                "contract_size": Decimal(str(info.get("contractSize", 1))),
                "raw_info": info,
                "is_active": True,
                "synced_at": datetime.now(timezone.utc),
            }

            stmt = pg_insert(InstrumentRule).values(row)
            stmt = stmt.on_conflict_do_update(
                constraint="instrument_rules_exchange_slug_symbol_market_type_key",
                index_elements=["exchange_slug", "symbol", "market_type"],
                set_={
                    "price_precision": stmt.excluded.price_precision,
                    "quantity_precision": stmt.excluded.quantity_precision,
                    "price_tick": stmt.excluded.price_tick,
                    "quantity_step": stmt.excluded.quantity_step,
                    "min_quantity": stmt.excluded.min_quantity,
                    "min_notional": stmt.excluded.min_notional,
                    "max_quantity": stmt.excluded.max_quantity,
                    "max_leverage": stmt.excluded.max_leverage,
                    "contract_size": stmt.excluded.contract_size,
                    "raw_info": stmt.excluded.raw_info,
                    "is_active": True,
                    "synced_at": stmt.excluded.synced_at,
                },
            )
            await db.execute(stmt)
            count += 1

        await db.flush()
        logger.info("Synced %d instrument rules for %s %s", count, self.exchange_slug, market_type)
        return count
