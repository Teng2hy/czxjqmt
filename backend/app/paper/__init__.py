"""PaperBroker — simulated trading engine with realistic matching.

Supports limit/market/stop-loss/take-profit orders, maker/taker commission,
and slippage simulation based on volume and volatility.
"""
from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
from typing import Literal

# ── Data models ──────────────────────────────────────────────────────────

OrderSide = Literal["buy", "sell"]
OrderType = Literal["market", "limit", "stop_loss", "take_profit"]
OrderStatus = Literal["pending", "open", "filled", "partially_filled", "cancelled", "rejected"]


@dataclass
class PaperOrder:
    """Simulated order."""
    id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: float | None = None  # limit price for limit orders, trigger for SL/TP
    filled_quantity: float = 0.0
    filled_price: float = 0.0
    status: OrderStatus = "pending"
    commission: float = 0.0
    slippage: float = 0.0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class PaperPosition:
    """Simulated position."""
    symbol: str
    side: str  # "long" | "short"
    quantity: float
    entry_price: float
    unrealized_pnl: float = 0.0
    stop_loss: float | None = None
    take_profit: float | None = None


@dataclass
class CommissionConfig:
    """Commission configuration per exchange."""
    maker_rate: float = 0.001   # 0.1% maker
    taker_rate: float = 0.0015  # 0.15% taker
    min_commission: float = 0.01

    @classmethod
    def for_exchange(cls, exchange_slug: str) -> "CommissionConfig":
        """Get commission config for a specific exchange."""
        configs = {
            "gate": cls(maker_rate=0.002, taker_rate=0.005, min_commission=0.01),
            "binance": cls(maker_rate=0.001, taker_rate=0.001, min_commission=0.01),
        }
        return configs.get(exchange_slug, cls())


@dataclass
class SlippageConfig:
    """Slippage simulation configuration."""
    base_slippage_bps: float = 5.0  # 0.05% base slippage
    volume_impact_factor: float = 0.1  # Impact from order size vs volume
    volatility_factor: float = 0.5  # Impact from ATR/volatility


class PaperBroker:
    """Advanced simulated trading broker with realistic order matching.

    Features:
    - Market/limit/stop-loss/take-profit order types
    - Maker/taker commission model
    - Slippage simulation based on volume and volatility
    - Thread-safe operations
    """

    def __init__(
        self,
        initial_balance: float = 100000.0,
        commission_config: CommissionConfig | None = None,
        slippage_config: SlippageConfig | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._balance = initial_balance
        self._initial_balance = initial_balance
        self._positions: dict[str, PaperPosition] = {}
        self._orders: dict[str, PaperOrder] = {}
        self._next_id = 1
        self._commission_config = commission_config or CommissionConfig()
        self._slippage_config = slippage_config or SlippageConfig()
        self._realized_pnl: float = 0.0
        self._total_commission: float = 0.0

    # ── Public API ────────────────────────────────────────────────────────

    def submit_order(
        self,
        symbol: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: float,
        price: float | None = None,
        stop_loss: float | None = None,
        take_profit: float | None = None,
    ) -> PaperOrder:
        """Submit a new order to the paper broker."""
        with self._lock:
            order_id = f"P-{self._next_id:06d}"
            self._next_id += 1

            # Validate
            if quantity <= 0:
                return PaperOrder(
                    id=order_id, symbol=symbol, side=side, order_type=order_type,
                    quantity=quantity, status="rejected",
                )

            # Check balance for buy orders
            if side == "buy" and order_type in ("market", "limit"):
                estimated_cost = (price or 0) * quantity
                if order_type == "market" and estimated_cost > self._balance:
                    # Try to use available balance
                    return PaperOrder(
                        id=order_id, symbol=symbol, side=side, order_type=order_type,
                        quantity=quantity, status="rejected",
                    )

            order = PaperOrder(
                id=order_id,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
            )

            # Market orders fill immediately
            if order_type == "market":
                order.status = "filled"
                order.filled_quantity = quantity
                # Slippage applied at match time, price set externally
            elif order_type == "limit":
                order.status = "open"
            elif order_type in ("stop_loss", "take_profit"):
                order.status = "open"

            self._orders[order_id] = order

            # Set SL/TP on existing position
            if stop_loss is not None or take_profit is not None:
                pos = self._positions.get(symbol)
                if pos:
                    if stop_loss is not None:
                        pos.stop_loss = stop_loss
                    if take_profit is not None:
                        pos.take_profit = take_profit

            return order

    def match_order(
        self,
        order: PaperOrder,
        market_price: float,
        market_high: float | None = None,
        market_low: float | None = None,
        market_volume: float | None = None,
        atr: float | None = None,
    ) -> PaperOrder:
        """Match an order against market data.

        Args:
            order: The order to match.
            market_price: Current market price (close).
            market_high: Bar high price (for limit order matching).
            market_low: Bar low price (for limit order matching).
            market_volume: Bar volume (for slippage calc).
            atr: Average True Range (for volatility slippage).
        """
        with self._lock:
            if order.status not in ("pending", "open"):
                return order

            high = market_high or market_price
            low = market_low or market_price

            # Calculate slippage
            slippage = self._calc_slippage(order, market_price, market_volume, atr)

            # Check if order can be filled
            filled = False
            fill_price = market_price

            if order.order_type == "market":
                filled = True
                if order.side == "buy":
                    fill_price = market_price * (1 + slippage)
                else:
                    fill_price = market_price * (1 - slippage)

            elif order.order_type == "limit":
                if order.side == "buy" and order.price and low <= order.price:
                    filled = True
                    fill_price = order.price  # Limit fills at limit price or better
                elif order.side == "sell" and order.price and high >= order.price:
                    filled = True
                    fill_price = order.price

            elif order.order_type == "stop_loss":
                trigger = order.price
                if trigger:
                    if order.side == "sell" and low <= trigger:
                        filled = True
                        fill_price = trigger * (1 - slippage)
                    elif order.side == "buy" and high >= trigger:
                        filled = True
                        fill_price = trigger * (1 + slippage)

            elif order.order_type == "take_profit":
                trigger = order.price
                if trigger:
                    if order.side == "sell" and high >= trigger:
                        filled = True
                        fill_price = trigger
                    elif order.side == "buy" and low <= trigger:
                        filled = True
                        fill_price = trigger

            if not filled:
                return order

            # Calculate commission
            notional = fill_price * order.quantity
            is_maker = order.order_type == "limit"
            commission = self._calc_commission(notional, is_maker)

            # Update order
            order.status = "filled"
            order.filled_quantity = order.quantity
            order.filled_price = fill_price
            order.commission = commission
            order.slippage = abs(fill_price - market_price) / market_price if market_price else 0
            order.updated_at = datetime.now(timezone.utc)

            # Update position and balance
            self._apply_fill(order)

            return order

    def cancel_order(self, order_id: str) -> PaperOrder | None:
        """Cancel an open order."""
        with self._lock:
            order = self._orders.get(order_id)
            if not order or order.status not in ("pending", "open"):
                return None
            order.status = "cancelled"
            order.updated_at = datetime.now(timezone.utc)
            return order

    def check_sl_tp(
        self,
        symbol: str,
        market_high: float,
        market_low: float,
        atr: float | None = None,
        volume: float | None = None,
    ) -> list[PaperOrder]:
        """Check and trigger stop-loss/take-profit orders for a position.

        Returns list of triggered orders.
        """
        with self._lock:
            pos = self._positions.get(symbol)
            if not pos:
                return []

            triggered = []

            # Check stop-loss
            if pos.stop_loss is not None:
                if pos.side == "long" and market_low <= pos.stop_loss:
                    order = self.submit_order(
                        symbol, "sell", "stop_loss", pos.quantity, pos.stop_loss,
                    )
                    matched = self.match_order(order, pos.stop_loss, market_high, market_low, volume, atr)
                    triggered.append(matched)
                elif pos.side == "short" and market_high >= pos.stop_loss:
                    order = self.submit_order(
                        symbol, "buy", "stop_loss", pos.quantity, pos.stop_loss,
                    )
                    matched = self.match_order(order, pos.stop_loss, market_high, market_low, volume, atr)
                    triggered.append(matched)

            # Check take-profit
            if pos.take_profit is not None:
                if pos.side == "long" and market_high >= pos.take_profit:
                    order = self.submit_order(
                        symbol, "sell", "take_profit", pos.quantity, pos.take_profit,
                    )
                    matched = self.match_order(order, pos.take_profit, market_high, market_low, volume, atr)
                    triggered.append(matched)
                elif pos.side == "short" and market_low <= pos.take_profit:
                    order = self.submit_order(
                        symbol, "buy", "take_profit", pos.quantity, pos.take_profit,
                    )
                    matched = self.match_order(order, pos.take_profit, market_high, market_low, volume, atr)
                    triggered.append(matched)

            return triggered

    def get_balance(self) -> float:
        """Get current balance."""
        with self._lock:
            return self._balance

    def get_positions(self) -> list[PaperPosition]:
        """Get all open positions."""
        with self._lock:
            return list(self._positions.values())

    def get_orders(self, symbol: str | None = None, status: str | None = None) -> list[PaperOrder]:
        """Get orders, optionally filtered by symbol and status."""
        with self._lock:
            orders = list(self._orders.values())
            if symbol:
                orders = [o for o in orders if o.symbol == symbol]
            if status:
                orders = [o for o in orders if o.status == status]
            return orders

    def get_state(self) -> dict:
        """Get full broker state."""
        with self._lock:
            return {
                "balance": self._balance,
                "initial_balance": self._initial_balance,
                "positions": [
                    {
                        "symbol": p.symbol,
                        "side": p.side,
                        "quantity": p.quantity,
                        "entry_price": p.entry_price,
                        "unrealized_pnl": p.unrealized_pnl,
                        "stop_loss": p.stop_loss,
                        "take_profit": p.take_profit,
                    }
                    for p in self._positions.values()
                ],
                "open_orders": [
                    {
                        "id": o.id,
                        "symbol": o.symbol,
                        "side": o.side,
                        "type": o.order_type,
                        "quantity": o.quantity,
                        "price": o.price,
                        "status": o.status,
                    }
                    for o in self._orders.values()
                    if o.status in ("pending", "open")
                ],
                "realized_pnl": self._realized_pnl,
                "total_commission": self._total_commission,
            }

    def reset(self, initial_balance: float = 100000.0) -> None:
        """Reset the paper broker to initial state."""
        with self._lock:
            self._balance = initial_balance
            self._initial_balance = initial_balance
            self._positions.clear()
            self._orders.clear()
            self._next_id = 1
            self._realized_pnl = 0.0
            self._total_commission = 0.0

    # ── Internal helpers ──────────────────────────────────────────────────

    def _apply_fill(self, order: PaperOrder) -> None:
        """Apply a filled order to balance and positions."""
        notional = order.filled_price * order.filled_quantity

        if order.side == "buy":
            self._balance -= (notional + order.commission)
            # Update or create position
            pos = self._positions.get(order.symbol)
            if pos and pos.side == "long":
                # Add to existing long
                total_qty = pos.quantity + order.filled_quantity
                avg_price = (pos.entry_price * pos.quantity + order.filled_price * order.filled_quantity) / total_qty
                pos.quantity = total_qty
                pos.entry_price = avg_price
            else:
                self._positions[order.symbol] = PaperPosition(
                    symbol=order.symbol,
                    side="long",
                    quantity=order.filled_quantity,
                    entry_price=order.filled_price,
                )
        else:  # sell
            pos = self._positions.get(order.symbol)
            if pos and pos.side == "long":
                # Close long position
                pnl = (order.filled_price - pos.entry_price) * order.filled_quantity - order.commission
                self._realized_pnl += pnl
                self._balance += (notional - order.commission)
                pos.quantity -= order.filled_quantity
                if pos.quantity <= 1e-10:
                    del self._positions[order.symbol]
            else:
                # Short sell
                self._balance += (notional - order.commission)
                self._positions[order.symbol] = PaperPosition(
                    symbol=order.symbol,
                    side="short",
                    quantity=order.filled_quantity,
                    entry_price=order.filled_price,
                )

        self._total_commission += order.commission

    def _calc_slippage(
        self,
        order: PaperOrder,
        market_price: float,
        volume: float | None = None,
        atr: float | None = None,
    ) -> float:
        """Calculate simulated slippage as a fraction of price."""
        config = self._slippage_config
        base = config.base_slippage_bps / 10000.0

        # Volume impact: larger orders relative to volume get more slippage
        volume_impact = 0.0
        if volume and volume > 0:
            order_notional = order.quantity * market_price
            volume_impact = (order_notional / (volume * market_price)) * config.volume_impact_factor

        # Volatility impact: higher ATR = more slippage
        volatility_impact = 0.0
        if atr and market_price > 0:
            volatility_impact = (atr / market_price) * config.volatility_factor

        # Market orders get more slippage than limit orders
        order_factor = 1.0 if order.order_type == "market" else 0.5

        total_slippage = (base + volume_impact + volatility_impact) * order_factor
        return min(total_slippage, 0.01)  # Cap at 1%

    def _calc_commission(self, notional: float, is_maker: bool) -> float:
        """Calculate commission for a trade."""
        config = self._commission_config
        rate = config.maker_rate if is_maker else config.taker_rate
        commission = notional * rate
        return max(commission, config.min_commission)


# ── Singleton instance ───────────────────────────────────────────────────

_paper_broker = PaperBroker()


def get_paper_broker() -> PaperBroker:
    """Get the singleton PaperBroker instance."""
    return _paper_broker
