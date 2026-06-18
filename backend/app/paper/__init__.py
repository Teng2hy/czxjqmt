"""Paper trading broker — simulated order execution."""
from __future__ import annotations

import logging
import random
import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class PaperOrder(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    intent_id: str | None = None
    strategy_id: str | None = None
    account_id: str = "default"
    exchange_order_id: str | None = None
    symbol: str
    side: str
    order_type: str = "market"
    quantity: float
    price: float | None = None
    filled_quantity: float = 0
    avg_fill_price: float | None = None
    fee: float | None = None
    status: str = "pending"
    error_message: str | None = None
    is_paper: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime | None = None


class PaperPosition(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    account_id: str = "default"
    strategy_id: str | None = None
    symbol: str
    side: str = "long"
    quantity: float
    entry_price: float
    mark_price: float | None = None
    unrealized_pnl: float = 0
    leverage: int = 1
    is_paper: bool = True
    opened_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime | None = None


class PaperBroker:
    """Simulated broker for paper trading.

    Maintains in-memory state: balance, positions, orders.
    Market orders execute at a simulated price with configurable slippage.
    """

    def __init__(
        self,
        initial_balance: float = 100000.0,
        fee_rate: float = 0.001,
        slippage: float = 0.0005,
    ) -> None:
        self.balance: float = initial_balance
        self.fee_rate = fee_rate
        self.slippage = slippage
        self.positions: dict[str, PaperPosition] = {}
        self.orders: dict[str, PaperOrder] = {}
        self._order_counter = 1000

    def _simulate_price(self, symbol: str) -> float:
        """Generate a simulated current price."""
        # In production this would fetch from exchange adapter
        base_prices: dict[str, float] = {
            "BTC/USDT": 65000.0, "ETH/USDT": 3500.0, "SOL/USDT": 150.0,
        }
        base = base_prices.get(symbol, 100.0)
        return base * (1 + random.uniform(-0.02, 0.02))

    def _next_order_id(self) -> str:
        self._order_counter += 1
        return f"PAPER-{self._order_counter}"

    def execute_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
        strategy_id: str | None = None,
    ) -> PaperOrder:
        """Execute a paper order."""
        current_price = self._simulate_price(symbol)

        # Determine fill price
        if order_type == "market":
            fill_price = current_price
            if side == "buy":
                fill_price *= (1 + self.slippage)
            else:
                fill_price *= (1 - self.slippage)
        else:
            fill_price = price if price is not None else current_price

        fee = fill_price * quantity * self.fee_rate
        total_cost = fill_price * quantity + (fee if side == "buy" else -fee)

        # Check balance for buy
        if side == "buy" and total_cost > self.balance:
            order = PaperOrder(
                strategy_id=strategy_id,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                status="rejected",
                error_message="Insufficient balance",
                created_at=datetime.now(timezone.utc),
            )
            self.orders[order.id] = order
            return order

        # Create filled order
        order = PaperOrder(
            strategy_id=strategy_id,
            exchange_order_id=self._next_order_id(),
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=fill_price,
            filled_quantity=quantity,
            avg_fill_price=fill_price,
            fee=round(fee, 8),
            status="filled",
            created_at=datetime.now(timezone.utc),
        )
        self.orders[order.id] = order

        # Update balance
        if side == "buy":
            self.balance -= total_cost
        else:
            self.balance += total_cost

        # Update position
        self._update_position(symbol, side, quantity, fill_price, strategy_id)

        return order

    def _update_position(
        self, symbol: str, side: str, quantity: float, price: float,
        strategy_id: str | None = None,
    ) -> None:
        pos_key = f"{symbol}_long"
        if side == "buy":
            if pos_key in self.positions:
                pos = self.positions[pos_key]
                total_qty = pos.quantity + quantity
                avg_price = (pos.entry_price * pos.quantity + price * quantity) / total_qty
                pos.quantity = round(total_qty, 8)
                pos.entry_price = round(avg_price, 8)
                pos.mark_price = price
                pos.updated_at = datetime.now(timezone.utc)
            else:
                self.positions[pos_key] = PaperPosition(
                    strategy_id=strategy_id,
                    symbol=symbol,
                    side="long",
                    quantity=quantity,
                    entry_price=price,
                    mark_price=price,
                    opened_at=datetime.now(timezone.utc),
                )
        elif side == "sell":
            if pos_key in self.positions:
                pos = self.positions[pos_key]
                realized_pnl = (price - pos.entry_price) * min(quantity, pos.quantity)
                self.balance += realized_pnl
                pos.quantity -= quantity
                pos.mark_price = price
                pos.updated_at = datetime.now(timezone.utc)
                if pos.quantity <= 0:
                    del self.positions[pos_key]

    def get_state(self) -> dict[str, Any]:
        return {
            "positions": list(self.positions.values()),
            "orders": list(self.orders.values()),
            "balance": round(self.balance, 2),
        }


# Singleton instance
_paper_broker: PaperBroker | None = None


def get_paper_broker() -> PaperBroker:
    global _paper_broker
    if _paper_broker is None:
        from app.core.config import get_settings
        settings = get_settings()
        _paper_broker = PaperBroker(
            initial_balance=settings.paper_initial_balance,
            fee_rate=settings.paper_fee_rate,
        )
    return _paper_broker
