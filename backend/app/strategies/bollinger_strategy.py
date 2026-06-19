"""Bollinger Breakout Strategy — trade on Bollinger Band breakouts.

Indicators: BOLL(20,2) + Volume + RSI(14)

Entry Long: Price breaks above upper band with volume confirmation
Entry Short: Price breaks below lower band with volume confirmation
Exit: Return to middle band (SMA20) or stop loss

Parameters:
  - bollPeriod: Bollinger period (default 20)
  - bollStdDev: Standard deviation multiplier (default 2.0)
  - rsiPeriod: RSI period (default 14)
  - volumeMaPeriod: Volume MA period (default 20)
  - rsiOverbought: RSI overbought level (default 70)
  - rsiOversold: RSI oversold level (default 30)
  - atrStopMultiplier: ATR-based stop loss multiplier (default 1.5)
  - atrTakeMultiplier: ATR-based take profit multiplier (default 2.0)
  - minRiskReward: Minimum risk/reward ratio (default 1.5)
  - positionSize: Position size as fraction of equity (default 0.1)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.backtest import KlineBar
from app.strategies.trend_pullback_vwap_atr import (
    StrategySignal,
    calc_atr,
    calc_rsi,
    ema,
    sma,
)


def calc_bollinger(
    prices: list[float], period: int = 20, std_dev_mult: float = 2.0
) -> dict[str, list[float]]:
    """Calculate Bollinger Bands — returns middle, upper, lower series."""
    n = len(prices)
    middle: list[float] = []
    upper: list[float] = []
    lower: list[float] = []

    for i in range(n):
        if i < period - 1:
            middle.append(0.0)
            upper.append(0.0)
            lower.append(0.0)
        else:
            subset = prices[i - period + 1: i + 1]
            avg = sum(subset) / period
            variance = sum((p - avg) ** 2 for p in subset) / period
            std = variance ** 0.5
            middle.append(avg)
            upper.append(avg + std_dev_mult * std)
            lower.append(avg - std_dev_mult * std)

    return {"middle": middle, "upper": upper, "lower": lower}


class BollingerBreakoutStrategy:
    """Bollinger Band Breakout Strategy."""

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        self.params = params or {}

    @property
    def boll_period(self) -> int:
        return int(self.params.get("bollPeriod", 20))

    @property
    def boll_std_dev(self) -> float:
        return float(self.params.get("bollStdDev", 2.0))

    @property
    def rsi_period(self) -> int:
        return int(self.params.get("rsiPeriod", 14))

    @property
    def volume_ma_period(self) -> int:
        return int(self.params.get("volumeMaPeriod", 20))

    @property
    def rsi_overbought(self) -> float:
        return float(self.params.get("rsiOverbought", 70))

    @property
    def rsi_oversold(self) -> float:
        return float(self.params.get("rsiOversold", 30))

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
    def min_bars(self) -> int:
        return max(self.boll_period, self.rsi_period + 1, self.volume_ma_period) + 5

    def compute_indicators(self, bars: list[KlineBar]) -> dict[str, list[float]]:
        """Compute all indicators."""
        closes = [b.close for b in bars]
        boll = calc_bollinger(closes, self.boll_period, self.boll_std_dev)
        atr = calc_atr(bars, 14)
        rsi = calc_rsi(closes, self.rsi_period)
        vol_ma = sma([b.volume for b in bars], self.volume_ma_period)
        return {
            "boll_middle": boll["middle"],
            "boll_upper": boll["upper"],
            "boll_lower": boll["lower"],
            "atr": atr,
            "rsi": rsi,
            "volume_ma": vol_ma,
            "closes": closes,
        }

    def check_entry(self, bars: list[KlineBar], ind: dict[str, list[float]]) -> StrategySignal:
        """Check for breakout entry signals."""
        signal = StrategySignal()
        n = len(bars)
        if n < self.min_bars:
            return signal

        i = n - 1
        close = ind["closes"][i]
        upper = ind["boll_upper"][i]
        lower = ind["boll_lower"][i]
        middle = ind["boll_middle"][i]
        atr_val = ind["atr"][i]
        rsi_val = ind["rsi"][i]
        vol = bars[i].volume
        vol_avg = ind["volume_ma"][i]

        if upper == 0 or lower == 0 or atr_val == 0 or vol_avg == 0:
            return signal

        # Volume confirmation
        volume_ok = vol > vol_avg

        # --- Long: Price breaks above upper band ---
        if close > upper and volume_ok:
            # RSI not overbought
            if rsi_val < self.rsi_overbought:
                stop_loss = close - atr_val * self.atr_stop_mult
                take_profit = close + atr_val * self.atr_take_mult
                risk = close - stop_loss
                reward = take_profit - close
                if risk > 0 and reward / risk >= self.min_risk_reward:
                    signal.signal = "long"
                    signal.stop_loss = stop_loss
                    signal.take_profit = take_profit
                    signal.reasons.append(
                        f"突破布林上轨: 价格 {close:.2f} > 上轨 {upper:.2f}"
                    )
                    signal.reasons.append(f"放量确认: 成交量 {vol:.0f} > 均量 {vol_avg:.0f}")
                    signal.reasons.append(f"RSI {rsi_val:.1f} < {self.rsi_overbought}")
                    return signal

        # --- Short: Price breaks below lower band ---
        if close < lower and volume_ok:
            # RSI not oversold
            if rsi_val > self.rsi_oversold:
                stop_loss = close + atr_val * self.atr_stop_mult
                take_profit = close - atr_val * self.atr_take_mult
                risk = stop_loss - close
                reward = close - take_profit
                if risk > 0 and reward / risk >= self.min_risk_reward:
                    signal.signal = "short"
                    signal.stop_loss = stop_loss
                    signal.take_profit = take_profit
                    signal.reasons.append(
                        f"跌破布林下轨: 价格 {close:.2f} < 下轨 {lower:.2f}"
                    )
                    signal.reasons.append(f"放量确认: 成交量 {vol:.0f} > 均量 {vol_avg:.0f}")
                    signal.reasons.append(f"RSI {rsi_val:.1f} > {self.rsi_oversold}")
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
        """Check exit conditions."""
        signal = StrategySignal()
        if not bars:
            return signal

        i = len(bars) - 1
        close = ind["closes"][i]
        middle = ind["boll_middle"][i]

        if position_side == "long":
            if close <= stop_loss:
                signal.signal = "short"
                signal.reasons.append(f"触发止损: {close:.2f} <= {stop_loss:.2f}")
                return signal
            if close >= take_profit:
                signal.signal = "short"
                signal.reasons.append(f"触发止盈: {close:.2f} >= {take_profit:.2f}")
                return signal
            # Return to middle band — trend exhaustion
            if middle > 0 and close < middle:
                signal.signal = "short"
                signal.reasons.append(f"回归中轨: {close:.2f} < 中轨 {middle:.2f}")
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
            if middle > 0 and close > middle:
                signal.signal = "long"
                signal.reasons.append(f"回归中轨: {close:.2f} > 中轨 {middle:.2f}")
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
        """Generate order intent from breakout signal."""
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
