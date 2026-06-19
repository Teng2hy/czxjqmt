"""SSE-based real-time market data service.

Provides Server-Sent Events (SSE) stream for frontend to receive
real-time ticker updates. Uses ccxt websocket or polling fallback
to get live prices, then broadcasts to connected SSE clients.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict
from typing import Any

from app.exchanges import get_adapter

logger = logging.getLogger(__name__)


class TickerCache:
    """In-memory cache for latest ticker data per symbol."""

    def __init__(self) -> None:
        self._data: dict[str, dict[str, Any]] = {}
        self._timestamp: dict[str, float] = {}

    def update(self, symbol: str, data: dict[str, Any]) -> None:
        self._data[symbol] = data
        self._timestamp[symbol] = time.time()

    def get(self, symbol: str) -> dict[str, Any] | None:
        return self._data.get(symbol)

    def get_all(self) -> dict[str, dict[str, Any]]:
        return dict(self._data)

    def is_stale(self, symbol: str, max_age: float = 30.0) -> bool:
        ts = self._timestamp.get(symbol, 0)
        return (time.time() - ts) > max_age


# Global singleton
_ticker_cache = TickerCache()


class SSEManager:
    """Manage SSE connections and broadcast ticker updates."""

    def __init__(self) -> None:
        # symbol → list of queues for connected clients
        self._clients: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._polling_tasks: dict[str, asyncio.Task] = {}
        self._polling = False

    def subscribe(self, symbol: str) -> asyncio.Queue:
        """Subscribe to updates for a symbol. Returns a queue to read events from."""
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._clients[symbol].append(queue)
        return queue

    def unsubscribe(self, symbol: str, queue: asyncio.Queue) -> None:
        """Unsubscribe from updates for a symbol."""
        if symbol in self._clients:
            try:
                self._clients[symbol].remove(queue)
            except ValueError:
                pass
            if not self._clients[symbol]:
                del self._clients[symbol]

    def broadcast(self, symbol: str, data: dict[str, Any]) -> None:
        """Broadcast data to all subscribers of a symbol."""
        for queue in self._clients.get(symbol, []):
            try:
                queue.put_nowait(data)
            except asyncio.QueueFull:
                # Drop oldest and try again
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    queue.put_nowait(data)
                except asyncio.QueueFull:
                    pass

    @property
    def client_count(self) -> int:
        return sum(len(qs) for qs in self._clients.values())

    async def start_polling(self, symbols: list[str], exchange_slug: str = "gate") -> None:
        """Start polling ticker data for given symbols."""
        self._polling = True
        for symbol in symbols:
            if symbol not in self._polling_tasks or self._polling_tasks[symbol].done():
                task = asyncio.create_task(
                    self._poll_ticker(symbol, exchange_slug)
                )
                self._polling_tasks[symbol] = task

    async def stop_polling(self) -> None:
        """Stop all polling tasks."""
        self._polling = False
        for task in self._polling_tasks.values():
            task.cancel()
        self._polling_tasks.clear()

    async def _poll_ticker(self, symbol: str, exchange_slug: str) -> None:
        """Poll ticker data for a single symbol."""
        adapter = get_adapter(exchange_slug)
        if not adapter:
            logger.error("No adapter for exchange: %s", exchange_slug)
            return

        try:
            while self._polling:
                try:
                    ticker = await adapter.fetch_ticker(symbol)
                    # Normalize and cache
                    data = {
                        "symbol": symbol,
                        "last": ticker.get("last"),
                        "bid": ticker.get("bid"),
                        "ask": ticker.get("ask"),
                        "high": ticker.get("high"),
                        "low": ticker.get("low"),
                        "volume": ticker.get("baseVolume"),
                        "change": ticker.get("change"),
                        "timestamp": ticker.get("timestamp"),
                    }
                    _ticker_cache.update(symbol, data)
                    self.broadcast(symbol, data)

                except Exception as e:
                    logger.warning("Ticker poll error for %s: %s", symbol, e)

                # Poll every 2 seconds
                await asyncio.sleep(2)
        except asyncio.CancelledError:
            pass
        finally:
            await adapter.close()


# Global SSE manager
sse_manager = SSEManager()


def get_ticker_cache() -> TickerCache:
    """Get the global ticker cache."""
    return _ticker_cache
