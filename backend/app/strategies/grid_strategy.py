"""Grid Trading Strategy — automated grid order placement.

Parameters:
  - gridCount: Number of grid levels (default 10)
  - upperPrice: Upper price boundary
  - lowerPrice: Lower price boundary
  - totalInvestment: Total investment amount
  - gridType: "arithmetic" or "geometric" (default arithmetic)
  - stopLossPct: Stop loss percentage below lower boundary (default 5%)
  - takeProfitPct: Take profit percentage above upper boundary (default 10%)

Generates multiple limit buy/sell OrderIntents at grid levels.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.backtest import KlineBar
from app.strategies.trend_pullback_vwap_atr import StrategySignal


class GridTradingStrategy:
    """Grid Trading Strategy — places orders at evenly-spaced price levels."""

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        self.params = params or {}

    @property
    def grid_count(self) -> int:
        return int(self.params.get("gridCount", 10))

    @property
    def upper_price(self) -> float:
        return float(self.params.get("upperPrice", 0))

    @property
    def lower_price(self) -> float:
        return float(self.params.get("lowerPrice", 0))

    @property
    def total_investment(self) -> float:
        return float(self.params.get("totalInvestment", 1000))

    @property
    def grid_type(self) -> str:
        return str(self.params.get("gridType", "arithmetic"))

    @property
    def stop_loss_pct(self) -> float:
        return float(self.params.get("stopLossPct", 5.0))

    @property
    def take_profit_pct(self) -> float:
        return float(self.params.get("takeProfitPct", 10.0))

    @property
    def position_size(self) -> float:
        return float(self.params.get("positionSize", 0.1))

    @property
    def min_bars(self) -> int:
        return 1

    def compute_grid_levels(self) -> list[float]:
        """Calculate grid price levels."""
        n = self.grid_count
        upper = self.upper_price
        lower = self.lower_price

        if n <= 0 or upper <= lower:
            return []

        if self.grid_type == "geometric":
            ratio = (upper / lower) ** (1.0 / n)
            return [lower * ratio ** i for i in range(n + 1)]
        else:
            step = (upper - lower) / n
            return [lower + step * i for i in range(n + 1)]

    def check_entry(self, bars: list[KlineBar], ind: dict | None = None) -> StrategySignal:
        """Grid strategy always generates signals if price is within range."""
        signal = StrategySignal()

        if not bars:
            return signal

        levels = self.compute_grid_levels()
        if not levels:
            return signal

        current_price = bars[-1].close

        # Find nearest grid level below current price (buy level)
        buy_level = None
        for i in range(len(levels) - 1):
            if levels[i] <= current_price <= levels[i + 1]:
                buy_level = levels[i]
                break

        if buy_level is None:
            if current_price < levels[0]:
                buy_level = levels[0]
            elif current_price > levels[-1]:
                # Price above grid range, signal to sell at top
                signal.signal = "short"
                signal.stop_loss = levels[-1] * (1 + self.stop_loss_pct / 100)
                signal.take_profit = levels[-1] * (1 - self.take_profit_pct / 100)
                signal.reasons.append(f"价格 {current_price:.2f} 超出网格上界 {levels[-1]:.2f}")
                return signal
            else:
                return signal

        # Price within grid range — buy at nearest lower level
        signal.signal = "long"
        stop_loss = self.lower_price * (1 - self.stop_loss_pct / 100)
        take_profit = self.upper_price * (1 + self.take_profit_pct / 100)
        signal.stop_loss = stop_loss
        signal.take_profit = take_profit
        signal.reasons.append(
            f"网格买入: 价格 {current_price:.2f} 在网格区间 "
            f"[{self.lower_price:.2f}, {self.upper_price:.2f}]"
        )
        signal.reasons.append(f"网格层级: {len(levels)} 层")
        signal.reasons.append(f"止损: {stop_loss:.2f}, 止盈: {take_profit:.2f}")

        return signal

    def check_exit(
        self,
        bars: list[KlineBar],
        ind: dict | None = None,
        entry_price: float = 0,
        stop_loss: float = 0,
        take_profit: float = 0,
        position_side: str = "long",
    ) -> StrategySignal:
        """Check exit conditions for grid position."""
        signal = StrategySignal()
        if not bars:
            return signal

        current_price = bars[-1].close
        levels = self.compute_grid_levels()

        if not levels:
            return signal

        if position_side == "long":
            # Sell at next grid level above entry
            for level in levels:
                if level > entry_price:
                    if current_price >= level:
                        signal.signal = "short"
                        signal.reasons.append(
                            f"网格卖出: 价格 {current_price:.2f} 达到网格位 {level:.2f}"
                        )
                        return signal
                    break

            # Stop loss
            if current_price <= stop_loss:
                signal.signal = "short"
                signal.reasons.append(f"触发网格止损: {current_price:.2f} <= {stop_loss:.2f}")
                return signal

        return signal

    def generate_batch_intents(
        self,
        bars: list[KlineBar],
        account_id: str,
        symbol: str,
        strategy_id: str | None = None,
        balance: float = 100000.0,
    ) -> list[dict[str, Any]]:
        """Generate all grid order intents at once."""
        levels = self.compute_grid_levels()
        if not levels:
            return []

        current_price = bars[-1].close if bars else 0
        per_level_amount = self.total_investment / len(levels)

        intents: list[dict[str, Any]] = []
        for i, level in enumerate(levels):
            if level >= current_price:
                # Sell level above — skip for initial grid setup
                continue

            quantity = per_level_amount / level if level > 0 else 0
            if quantity <= 0:
                continue

            # Find the sell level (next grid level up)
            sell_idx = min(i + 1, len(levels) - 1)
            take_profit = levels[sell_idx]
            stop_loss = self.lower_price * (1 - self.stop_loss_pct / 100)

            intents.append({
                "account_id": account_id,
                "symbol": symbol,
                "side": "buy",
                "order_type": "limit",
                "quantity": round(quantity, 8),
                "price": round(level, 4),
                "strategy_id": strategy_id,
                "stop_loss": round(stop_loss, 4),
                "take_profit": round(take_profit, 4),
                "risk_reward_ratio": round(
                    (take_profit - level) / (level - stop_loss), 2
                ) if (level - stop_loss) > 0 else 0,
                "reasons": [f"网格买入层{i}: 价格 {level:.2f}"],
                "is_paper": True,
            })

        return intents

    def generate_order_intent(
        self,
        bars: list[KlineBar],
        account_id: str,
        symbol: str,
        strategy_id: str | None = None,
        balance: float = 100000.0,
    ) -> dict[str, Any] | None:
        """Generate single order intent (nearest grid level)."""
        signal = self.check_entry(bars)
        if signal.signal != "long":
            return None

        current_price = bars[-1].close
        position_value = balance * self.position_size
        quantity = position_value / current_price if current_price > 0 else 0

        if quantity <= 0:
            return None

        return {
            "account_id": account_id,
            "symbol": symbol,
            "side": "buy",
            "order_type": "limit",
            "quantity": round(quantity, 8),
            "price": round(current_price, 4),
            "strategy_id": strategy_id,
            "stop_loss": signal.stop_loss,
            "take_profit": signal.take_profit,
            "reasons": signal.reasons,
            "is_paper": True,
        }
