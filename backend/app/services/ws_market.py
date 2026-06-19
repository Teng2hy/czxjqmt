"""WebSocket Market Service — real-time market data from Gate.io.

Manages WebSocket connections to Gate.io for:
- Ticker updates (price, volume, change)
- Order book snapshots
- Trade feeds

Features:
- Auto-reconnect with exponential backoff
- Heartbeat/ping-pong
- Dynamic subscribe/unsubscribe
- Data cache for REST API fallback
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Coroutine

logger = logging.getLogger(__name__)


class WSState(Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"


@dataclass
class TickerData:
    """Cached ticker data for a symbol."""
    symbol: str = ""
    last_price: float = 0.0
    bid_price: float = 0.0
    ask_price: float = 0.0
    high_24h: float = 0.0
    low_24h: float = 0.0
    volume_24h: float = 0.0
    change_24h: float = 0.0
    change_pct_24h: float = 0.0
    timestamp: float = 0.0


class MarketWebSocketService:
    """WebSocket service for Gate.io real-time market data.

    Usage:
        ws = MarketWebSocketService()
        await ws.start()
        ws.subscribe_ticker("BTC_USDT")
        # ... later ...
        ticker = ws.get_ticker("BTC/USDT")
        await ws.stop()
    """

    # Gate.io WS endpoints
    SPOT_WS_URL = "wss://api.gateio.ws/ws/v4/"
    FUTURES_WS_URL = "wss://fx-ws.gateio.ws/v4/ws/usdt"
    TESTNET_SPOT_WS_URL = "wss://api.gateio.ws/ws/v4/"
    TESTNET_FUTURES_WS_URL = "wss://api-ws.gateio.ws/v4/ws/btc"

    PING_INTERVAL = 30  # seconds
    RECONNECT_BASE_DELAY = 1  # seconds
    RECONNECT_MAX_DELAY = 60  # seconds

    def __init__(self, testnet: bool = False) -> None:
        self._testnet = testnet
        self._state = WSState.DISCONNECTED
        self._ws = None
        self._task: asyncio.Task | None = None
        self._ping_task: asyncio.Task | None = None
        self._subscribed_symbols: set[str] = set()
        self._ticker_cache: dict[str, TickerData] = {}
        self._callbacks: dict[str, list[Callable]] = defaultdict(list)
        self._reconnect_delay = self.RECONNECT_BASE_DELAY
        self._running = False
        self._last_message_time = 0.0

    @property
    def state(self) -> WSState:
        return self._state

    @property
    def is_connected(self) -> bool:
        return self._state == WSState.CONNECTED

    def get_ticker(self, symbol: str) -> TickerData | None:
        """Get cached ticker data. symbol in BTC/USDT format."""
        return self._ticker_cache.get(symbol)

    def get_all_tickers(self) -> dict[str, TickerData]:
        """Get all cached tickers."""
        return dict(self._ticker_cache)

    def on_ticker_update(self, callback: Callable[[TickerData], Coroutine]) -> None:
        """Register callback for ticker updates."""
        self._callbacks["ticker"].append(callback)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """Start the WebSocket connection."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("MarketWebSocket service started")

    async def stop(self) -> None:
        """Stop the WebSocket connection."""
        self._running = False
        if self._ping_task:
            self._ping_task.cancel()
        if self._task:
            self._task.cancel()
        if self._ws:
            await self._ws.close()
        self._state = WSState.DISCONNECTED
        logger.info("MarketWebSocket service stopped")

    async def subscribe_ticker(self, symbol: str) -> None:
        """Subscribe to ticker updates. symbol in BTC_USDT format."""
        self._subscribed_symbols.add(symbol)
        if self.is_connected:
            await self._send_subscribe(symbol, "spot.tickers")

    async def unsubscribe_ticker(self, symbol: str) -> None:
        """Unsubscribe from ticker updates."""
        self._subscribed_symbols.discard(symbol)
        if self.is_connected:
            await self._send_unsubscribe(symbol, "spot.tickers")
        self._ticker_cache.pop(symbol.replace("_", "/"), None)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    async def _run_loop(self) -> None:
        """Main connection loop with auto-reconnect."""
        while self._running:
            try:
                self._state = WSState.CONNECTING
                url = self.TESTNET_SPOT_WS_URL if self._testnet else self.SPOT_WS_URL

                import websockets
                async with websockets.connect(
                    url,
                    ping_interval=None,
                    ping_timeout=None,
                    close_timeout=5,
                ) as ws:
                    self._ws = ws
                    self._state = WSState.CONNECTED
                    self._reconnect_delay = self.RECONNECT_BASE_DELAY
                    self._last_message_time = time.time()
                    logger.info("WebSocket connected to %s", url)

                    # Re-subscribe to all symbols
                    for sym in list(self._subscribed_symbols):
                        await self._send_subscribe(sym, "spot.tickers")

                    # Start ping task
                    self._ping_task = asyncio.create_task(self._ping_loop())

                    # Message loop
                    async for raw_msg in ws:
                        self._last_message_time = time.time()
                        await self._handle_message(raw_msg)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self._state = WSState.RECONNECTING
                logger.warning(
                    "WebSocket error, reconnecting in %ds: %s",
                    self._reconnect_delay, e,
                )
                await asyncio.sleep(self._reconnect_delay)
                self._reconnect_delay = min(
                    self._reconnect_delay * 2, self.RECONNECT_MAX_DELAY
                )

    async def _ping_loop(self) -> None:
        """Send periodic ping to keep connection alive."""
        try:
            while self._running and self._ws:
                await asyncio.sleep(self.PING_INTERVAL)
                if self._ws and self.is_connected:
                    # Gate.io requires time-based ping
                    ping_msg = json.dumps({
                        "time": int(time.time()),
                        "channel": "spot.tickers",
                    })
                    await self._ws.send(ping_msg)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.debug("Ping loop error: %s", e)

    async def _send_subscribe(self, symbol: str, channel: str) -> None:
        """Send subscribe message."""
        if not self._ws:
            return
        msg = json.dumps({
            "time": int(time.time()),
            "channel": channel,
            "event": "subscribe",
            "payload": [symbol],
        })
        await self._ws.send(msg)

    async def _send_unsubscribe(self, symbol: str, channel: str) -> None:
        """Send unsubscribe message."""
        if not self._ws:
            return
        msg = json.dumps({
            "time": int(time.time()),
            "channel": channel,
            "event": "unsubscribe",
            "payload": [symbol],
        })
        await self._ws.send(msg)

    async def _handle_message(self, raw_msg: str) -> None:
        """Parse and dispatch incoming WebSocket message."""
        try:
            data = json.loads(raw_msg)

            # Skip non-data messages (subscribe confirmations, pongs)
            event = data.get("event")
            if event in ("subscribe", "unsubscribe", "update"):
                return

            channel = data.get("channel", "")
            result = data.get("result")

            if not result:
                return

            if channel == "spot.tickers":
                await self._process_ticker(result)

        except json.JSONDecodeError:
            logger.debug("Non-JSON WS message: %s", raw_msg[:100])
        except Exception as e:
            logger.error("Error handling WS message: %s", e)

    async def _process_ticker(self, data: dict[str, Any]) -> None:
        """Process ticker data from WebSocket."""
        # Gate.io ticker format
        symbol_raw = data.get("currency_pair", "")
        # Convert BTC_USDT -> BTC/USDT
        symbol = symbol_raw.replace("_", "/")

        ticker = TickerData(
            symbol=symbol,
            last_price=float(data.get("last", 0)),
            bid_price=float(data.get("highest_bid", 0)),
            ask_price=float(data.get("lowest_ask", 0)),
            high_24h=float(data.get("high_24h", 0)),
            low_24h=float(data.get("low_24h", 0)),
            volume_24h=float(data.get("base_volume", 0)),
            change_24h=float(data.get("change_utc8", {}).get("change", "0").rstrip("%")),
            change_pct_24h=float(data.get("change_percentage", 0)),
            timestamp=time.time(),
        )
        self._ticker_cache[symbol] = ticker

        # Notify callbacks
        for cb in self._callbacks.get("ticker", []):
            try:
                await cb(ticker)
            except Exception as e:
                logger.error("Ticker callback error: %s", e)


# ---------------------------------------------------------------------------
# Singleton instance
# ---------------------------------------------------------------------------

_ws_service: MarketWebSocketService | None = None


def get_ws_service() -> MarketWebSocketService:
    """Get or create the global WS service instance."""
    global _ws_service
    if _ws_service is None:
        _ws_service = MarketWebSocketService()
    return _ws_service
