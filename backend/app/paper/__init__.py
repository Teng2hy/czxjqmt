"""PaperBroker — simulated order execution for paper trading.

Maintains an in-memory account with virtual balance, positions and order history.
Thread-safe via asyncio.Lock.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from ..models.base import generate_uuid


@dataclass
class PaperPosition:
    """A simulated position."""
    id: str
    account_id: str
    strategy_id: str
    symbol: str
    side: Literal["long", "short"]
    quantity: Decimal
    entry_price: Decimal
    mark_price: Decimal
    unrealized_pnl: Decimal = Decimal("0")
    leverage: int = 1
    is_paper: bool = True
    opened_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class PaperOrder:
    """A simulated order."""
    id: str
    intent_id: str | None
    strategy_id: str
    account_id: str
    exchange_order_id: str
    symbol: str
    side: Literal["buy", "sell"]
    order_type: Literal["market", "limit"]
    quantity: Decimal
    price: Decimal
    filled_quantity: Decimal
    avg_fill_price: Decimal
    fee: Decimal
    status: Literal["filled", "canceled", "rejected"] = "filled"
    error_message: str | None = None
    is_paper: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class PaperBroker:
    """In-memory paper trading broker with thread-safe async operations."""

    def __init__(self, initial_balance: float = 100000.0, taker_fee: float = 0.001) -> None:
        self._balance = Decimal(str(initial_balance))
        self._initial_balance = Decimal(str(initial_balance))
        self._taker_fee = Decimal(str(taker_fee))
        self._positions: dict[str, PaperPosition] = {}
        self._orders: list[PaperOrder] = []
        self._order_counter = 0
        self._lock = asyncio.Lock()
        # Simulated prices for paper trading
        self._mock_prices: dict[str, float] = {
            "BTC/USDT": 30505.53,
            "ETH/USDT": 1850.32,
            "SOL/USDT": 22.45,
        }

    async def submit_order(
        self,
        strategy_id: str,
        symbol: str,
        side: Literal["buy", "sell"],
        order_type: Literal["market", "limit"] = "market",
        quantity: float = 0.0,
        price: float | None = None,
        account_id: str = "default",
        intent_id: str | None = None,
    ) -> PaperOrder:
        """Submit an order to the paper broker."""
        async with self._lock:
            self._order_counter += 1
            exec_price = Decimal(str(price)) if price else Decimal(str(self._get_mock_price(symbol)))
            qty = Decimal(str(quantity))
            fee = exec_price * qty * self._taker_fee

            # Market orders fill immediately
            if order_type == "market":
                filled_qty = qty
                avg_price = exec_price
            else:
                filled_qty = qty  # Simplified: limit orders also fill immediately in paper
                avg_price = exec_price

            order = PaperOrder(
                id=generate_uuid(),
                intent_id=intent_id,
                strategy_id=strategy_id,
                account_id=account_id,
                exchange_order_id=f"PAPER-{1000 + self._order_counter}",
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=qty,
                price=exec_price,
                filled_quantity=filled_qty,
                avg_fill_price=avg_price,
                fee=fee,
            )
            self._orders.append(order)

            # Update balance and positions
            cost = avg_price * filled_qty + fee
            if side == "buy":
                self._balance -= cost
                self._open_or_add_position(
                    account_id, strategy_id, symbol, "long", filled_qty, avg_price
                )
            else:
                self._balance += avg_price * filled_qty - fee
                self._close_or_reduce_position(
                    account_id, strategy_id, symbol, filled_qty, avg_price
                )

            return order

    async def get_positions(self) -> list[dict]:
        """Return all open positions as dicts."""
        async with self._lock:
            return [
                {
                    "id": p.id,
                    "account_id": p.account_id,
                    "strategy_id": p.strategy_id,
                    "symbol": p.symbol,
                    "side": p.side,
                    "quantity": str(p.quantity),
                    "entry_price": str(p.entry_price),
                    "mark_price": str(p.mark_price),
                    "unrealized_pnl": str(p.unrealized_pnl),
                    "leverage": p.leverage,
                    "is_paper": p.is_paper,
                    "opened_at": p.opened_at.isoformat(),
                    "updated_at": p.updated_at.isoformat(),
                }
                for p in self._positions.values()
            ]

    async def get_orders(self) -> list[dict]:
        """Return all paper orders as dicts."""
        async with self._lock:
            return [
                {
                    "id": o.id,
                    "intent_id": o.intent_id,
                    "strategy_id": o.strategy_id,
                    "account_id": o.account_id,
                    "exchange_order_id": o.exchange_order_id,
                    "symbol": o.symbol,
                    "side": o.side,
                    "order_type": o.order_type,
                    "quantity": str(o.quantity),
                    "price": str(o.price),
                    "filled_quantity": str(o.filled_quantity),
                    "avg_fill_price": str(o.avg_fill_price),
                    "fee": str(o.fee),
                    "status": o.status,
                    "error_message": o.error_message,
                    "is_paper": o.is_paper,
                    "created_at": o.created_at.isoformat(),
                    "updated_at": o.updated_at.isoformat(),
                }
                for o in self._orders
            ]

    async def get_balance(self) -> float:
        """Return current paper balance."""
        async with self._lock:
            return float(self._balance)

    async def get_state(self) -> dict:
        """Return full broker state for the API response."""
        positions = await self.get_positions()
        orders = await self.get_orders()
        balance = await self.get_balance()
        return {"positions": positions, "orders": orders, "balance": balance}

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_mock_price(self, symbol: str) -> float:
        """Get a simulated market price with small random variation."""
        import random
        base = self._mock_prices.get(symbol, 100.0)
        variation = base * random.uniform(-0.001, 0.001)
        return round(base + variation, 2)

    def _open_or_add_position(
        self,
        account_id: str,
        strategy_id: str,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
    ) -> None:
        """Open a new position or add to an existing one."""
        key = f"{account_id}:{strategy_id}:{symbol}:{side}"
        now = datetime.now(timezone.utc)
        if key in self._positions:
            pos = self._positions[key]
            total_qty = pos.quantity + quantity
            pos.entry_price = (pos.entry_price * pos.quantity + price * quantity) / total_qty
            pos.quantity = total_qty
            pos.mark_price = price
            pos.updated_at = now
        else:
            self._positions[key] = PaperPosition(
                id=generate_uuid(),
                account_id=account_id,
                strategy_id=strategy_id,
                symbol=symbol,
                side=side,  # type: ignore[arg-type]
                quantity=quantity,
                entry_price=price,
                mark_price=price,
                opened_at=now,
                updated_at=now,
            )

    def _close_or_reduce_position(
        self,
        account_id: str,
        strategy_id: str,
        symbol: str,
        quantity: Decimal,
        price: Decimal,
    ) -> None:
        """Close or reduce a long position (simplified: sell = close long)."""
        # Find the matching long position
        key = f"{account_id}:{strategy_id}:{symbol}:long"
        if key in self._positions:
            pos = self._positions[key]
            pos.quantity -= quantity
            pos.mark_price = price
            pos.unrealized_pnl = (price - pos.entry_price) * pos.quantity
            pos.updated_at = datetime.now(timezone.utc)
            if pos.quantity <= 0:
                del self._positions[key]


# Module-level singleton
_broker: PaperBroker | None = None


def get_paper_broker() -> PaperBroker:
    """Get or create the global PaperBroker instance."""
    global _broker
    if _broker is None:
        _broker = PaperBroker()
    return _broker
