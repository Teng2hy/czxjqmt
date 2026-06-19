"""MA Crossover Strategy — trade on moving average crossover signals.

Indicators: Fast MA + Slow MA + (optional) Trend MA

Entry Long: Fast MA crosses above Slow MA (golden cross), Trend MA confirms uptrend
Entry Short: Fast MA crosses below Slow MA (death cross), Trend MA confirms downtrend

Parameters:
  - fastPeriod: Fast MA period (default 10)
  - slowPeriod: Slow MA period (default 30)
  - trendPeriod: Trend MA period for filter (default 60, 0 to disable)
  - maType: "sma" or "ema" (default ema)
  - atrStopMultiplier: ATR stop loss multiplier (default 1.5)
  - atrTakeMultiplier: ATR take profit multiplier (default 2.0)
  - minRiskReward: Minimum risk/reward ratio (default 1.5)
  - positionSize: Position size as fraction of equity (default 0.1)
  - rsiPeriod: RSI filter period (default 14)
  - rsiFilter: Enable RSI trend confirmation (default True)
"""
from __future__ import annotations

from typing import Any

from app.backtest import KlineBar
from app.strategies.trend_pullback_vwap_atr import (
    StrategySignal,
    calc_atr,
    calc_rsi,
    ema,
    sma,
)


class MACrossStrategy:
    """Moving Average Crossover Strategy."""

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        self.params = params or {}

    @property
    def fast_period(self) -> int:
        return int(self.params.get("fastPeriod", 10))

    @property
    def slow_period(self) -> int:
        return int(self.params.get("slowPeriod", 30))

    @property
    def trend_period(self) -> int:
        return int(self.params.get("trendPeriod", 60))

    @property
    def ma_type(self) -> str:
        return str(self.params.get("maType", "ema"))

    @property
    def atr_stop_mult(self) -> float:
        return float(self.params.get("atrStopMultiplier", 1.5))

    @property
    def atr_take_mult(self) -> float:
        return float(self.params.get("atrTakeMultiplier", 2.0))

    @property
    def min_risk_reward(self) -> float:
        return float(self.params.get("minRiskReward", 1.5))

    @property
    def position_size(self) -> float:
        return float(self.params.get("positionSize", 0.1))

    @property
    def rsi_period(self) -> int:
        return int(self.params.get("rsiPeriod", 14))

    @property
    def rsi_filter(self) -> bool:
        return bool(self.params.get("rsiFilter", True))

    @property
    def min_bars(self) -> int:
        needed = max(self.fast_period, self.slow_period, self.trend_period) + 5
        if self.rsi_filter:
            needed = max(needed, self.rsi_period + 5)
        return needed

    def _ma(self, data: list[float], period: int) -> list[float]:
        """Calculate MA based on configured type."""
        if self.ma_type == "ema":
            return ema(data, period)
        return sma(data, period)

    def compute_indicators(self, bars: list[KlineBar]) -> dict[str, list[float]]:
        """Compute all indicators."""
        closes = [b.close for b in bars]
        fast_ma = self._ma(closes, self.fast_period)
        slow_ma = self._ma(closes, self.slow_period)
        trend_ma = self._ma(closes, self.trend_period) if self.trend_period > 0 else []
        atr = calc_atr(bars, 14)
        rsi = calc_rsi(closes, self.rsi_period) if self.rsi_filter else []
        return {
            "fast_ma": fast_ma,
            "slow_ma": slow_ma,
            "trend_ma": trend_ma,
            "atr": atr,
            "rsi": rsi,
            "closes": closes,
        }

    def check_entry(self, bars: list[KlineBar], ind: dict[str, list[float]]) -> StrategySignal:
        """Check for crossover entry signals."""
        signal = StrategySignal()
        n = len(bars)
        if n < self.min_bars:
            return signal

        i = n - 1
        close = ind["closes"][i]
        fast = ind["fast_ma"][i]
        slow = ind["slow_ma"][i]
        prev_fast = ind["fast_ma"][i - 1]
        prev_slow = ind["slow_ma"][i - 1]
        atr_val = ind["atr"][i]

        if fast == 0 or slow == 0 or atr_val == 0:
            return signal

        # Trend filter
        trend_ok_long = True
        trend_ok_short = True
        if self.trend_period > 0 and ind["trend_ma"]:
            trend = ind["trend_ma"][i]
            if trend > 0:
                trend_ok_long = close > trend
                trend_ok_short = close < trend

        # RSI filter
        rsi_ok_long = True
        rsi_ok_short = True
        if self.rsi_filter and ind["rsi"]:
            rsi_val = ind["rsi"][i]
            rsi_ok_long = 30 < rsi_val < 70
            rsi_ok_short = 30 < rsi_val < 70

        # --- Golden Cross: Fast MA crosses above Slow MA ---
        if prev_fast <= prev_slow and fast > slow:
            if trend_ok_long and rsi_ok_long:
                stop_loss = close - atr_val * self.atr_stop_mult
                take_profit = close + atr_val * self.atr_take_mult
                risk = close - stop_loss
                reward = take_profit - close
                if risk > 0 and reward / risk >= self.min_risk_reward:
                    signal.signal = "long"
                    signal.stop_loss = stop_loss
                    signal.take_profit = take_profit
                    signal.reasons.append(
                        f"金叉: 快线({fast:.2f}) 上穿 慢线({slow:.2f})"
                    )
                    if self.trend_period > 0:
                        signal.reasons.append(
                            f"趋势确认: 价格 {close:.2f} > 趋势线 {ind['trend_ma'][i]:.2f}"
                        )
                    return signal

        # --- Death Cross: Fast MA crosses below Slow MA ---
        if prev_fast >= prev_slow and fast < slow:
            if trend_ok_short and rsi_ok_short:
                stop_loss = close + atr_val * self.atr_stop_mult
                take_profit = close - atr_val * self.atr_take_mult
                risk = stop_loss - close
                reward = close - take_profit
                if risk > 0 and reward / risk >= self.min_risk_reward:
                    signal.signal = "short"
                    signal.stop_loss = stop_loss
                    signal.take_profit = take_profit
                    signal.reasons.append(
                        f"死叉: 快线({fast:.2f}) 下穿 慢线({slow:.2f})"
                    )
                    if self.trend_period > 0:
                        signal.reasons.append(
                            f"趋势确认: 价格 {close:.2f} < 趋势线 {ind['trend_ma'][i]:.2f}"
                        )
                    return signal

        return signal

    def check_exit(
        self,
        bars: list[KlineBar],
        ind: dict[str, list[float]],
        entry_price: float = 0,
        stop_loss: float = 0,
        take_profit: float = 0,
        position_side: str = "long",
    ) -> StrategySignal:
        """Check exit conditions — reverse cross or SL/TP."""
        signal = StrategySignal()
        if not bars:
            return signal

        i = len(bars) - 1
        close = ind["closes"][i]
        fast = ind["fast_ma"][i]
        slow = ind["slow_ma"][i]

        if fast == 0 or slow == 0:
            return signal

        if position_side == "long":
            if close <= stop_loss:
                signal.signal = "short"
                signal.reasons.append(f"触发止损: {close:.2f} <= {stop_loss:.2f}")
                return signal
            if close >= take_profit:
                signal.signal = "short"
                signal.reasons.append(f"触发止盈: {close:.2f} >= {take_profit:.2f}")
                return signal
            # Death cross while in long position
            if fast < slow:
                signal.signal = "short"
                signal.reasons.append(f"死叉平仓: 快线({fast:.2f}) < 慢线({slow:.2f})")
                return signal

        elif position_side == "short":
            if close >= stop_loss:
                signal.signal = "long"
                signal.reasons.append(f"触发止损: {close:.2f} >= {stop_loss:.2f}")
                return signal
            if close <= take_profit:
                signal.signal = "long"
                signal.reasons.append(f"触发止盈: {close:.2f} <= {take_profit:.2f}")
                return signal
            # Golden cross while in short position
            if fast > slow:
                signal.signal = "long"
                signal.reasons.append(f"金叉平仓: 快线({fast:.2f}) > 慢线({slow:.2f})")
                return signal

        return signal

    def generate_order_intent(
        self,
        bars: list[KlineBar],
        account_id: str,
        symbol: str,
        strategy_id: str | None = None,
        balance: float = 100000.0,
    ) -> dict[str, Any] | None:
        """Generate order intent from crossover signal."""
        ind = self.compute_indicators(bars)
        sig = self.check_entry(bars, ind)
        if sig.signal is None:
            return None

        close = bars[-1].close
        position_value = balance * self.position_size
        quantity = position_value / close if close > 0 else 0
        if quantity <= 0:
            return None

        side = "buy" if sig.signal == "long" else "sell"
        return {
            "account_id": account_id,
            "symbol": symbol,
            "side": side,
            "order_type": "market",
            "quantity": round(quantity, 8),
            "price": None,
            "strategy_id": strategy_id,
            "stop_loss": round(sig.stop_loss, 4),
            "take_profit": round(sig.take_profit, 4),
            "reasons": sig.reasons,
            "is_paper": True,
        }
