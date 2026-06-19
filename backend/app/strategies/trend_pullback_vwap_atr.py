"""Trend Pullback VWAP ATR Strategy — default strategy implementation.

Indicators: EMA20, EMA50, EMA200, VWAP, ATR14, RSI14, Volume MA20

Entry (Long):
  1. Close > EMA200 (major uptrend)
  2. EMA50 > EMA200 (mid-term uptrend)
  3. Price pulls back to EMA20 / EMA50 / VWAP
  4. Current bar reclaims EMA20 or VWAP
  5. RSI > 50 (bullish momentum)
  6. Volume > 20-bar average (volume confirmation)
  7. Stop-loss distance within risk limits
  8. Expected risk/reward >= 1.5

Exit:
  1. Stop-loss hit (1.5x ATR from entry)
  2. Take-profit hit (2.0x ATR from entry, R:R = 1:2)
  3. Close < EMA50
  4. Risk rule triggered
  5. Strategy stopped

The strategy generates OrderIntents (does NOT submit directly).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.backtest import KlineBar


# ---------------------------------------------------------------------------
# Indicator helpers
# ---------------------------------------------------------------------------

def ema(prices: list[float], period: int) -> list[float]:
    """Exponential moving average — returns full series."""
    if not prices or period <= 0:
        return []
    result: list[float] = []
    multiplier = 2.0 / (period + 1)
    # Seed with SMA of first `period` values
    seed = sum(prices[:period]) / period
    result.extend([0.0] * (period - 1))
    result.append(seed)
    for price in prices[period:]:
        result.append((price - result[-1]) * multiplier + result[-1])
    return result


def sma(prices: list[float], period: int) -> list[float]:
    """Simple moving average — returns full series."""
    if not prices or period <= 0 or len(prices) < period:
        return []
    result: list[float] = []
    for i in range(len(prices)):
        if i < period - 1:
            result.append(0.0)
        else:
            result.append(sum(prices[i - period + 1: i + 1]) / period)
    return result


def calc_atr(bars: list[KlineBar], period: int = 14) -> list[float]:
    """Average True Range — returns full series."""
    if len(bars) < 2:
        return []
    trs: list[float] = [bars[0].high - bars[0].low]
    for i in range(1, len(bars)):
        hl = bars[i].high - bars[i].low
        hc = abs(bars[i].high - bars[i - 1].close)
        lc = abs(bars[i].low - bars[i - 1].close)
        trs.append(max(hl, hc, lc))
    # ATR as EMA of TR
    return ema(trs, period)


def calc_rsi(prices: list[float], period: int = 14) -> list[float]:
    """RSI — returns full series."""
    if len(prices) < period + 1:
        return [50.0] * len(prices)
    result: list[float] = [50.0] * period
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, period + 1):
        change = prices[i] - prices[i - 1]
        gains.append(max(change, 0))
        losses.append(max(-change, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        result.append(100.0)
    else:
        rs = avg_gain / avg_loss
        result.append(100.0 - 100.0 / (1.0 + rs))
    for i in range(period + 1, len(prices)):
        change = prices[i] - prices[i - 1]
        gain = max(change, 0)
        loss = max(-change, 0)
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        if avg_loss == 0:
            result.append(100.0)
        else:
            rs = avg_gain / avg_loss
            result.append(100.0 - 100.0 / (1.0 + rs))
    return result


def calc_vwap(bars: list[KlineBar], period: int = 20) -> list[float]:
    """VWAP — rolling volume-weighted average price."""
    result: list[float] = []
    for i in range(len(bars)):
        if i < period - 1:
            # Use available data
            subset = bars[: i + 1]
        else:
            subset = bars[i - period + 1: i + 1]
        total_vol = sum(b.volume for b in subset)
        if total_vol > 0:
            vwap = sum((b.high + b.low + b.close) / 3 * b.volume for b in subset) / total_vol
        else:
            vwap = (subset[-1].high + subset[-1].low + subset[-1].close) / 3
        result.append(vwap)
    return result


# ---------------------------------------------------------------------------
# Strategy signal types
# ---------------------------------------------------------------------------

SignalType = Literal["long", "short", None]


@dataclass
class StrategySignal:
    """Output of strategy evaluation on a bar."""
    signal: SignalType = None
    stop_loss: float = 0.0
    take_profit: float = 0.0
    reasons: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Core strategy logic
# ---------------------------------------------------------------------------

class TrendPullbackVwapAtrStrategy:
    """Trend Pullback VWAP ATR Strategy.

    Generates OrderIntents (does NOT submit directly — goes through risk engine).
    """

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        self.params = params or {}

    # -- Parameter accessors with defaults --

    @property
    def ema_fast(self) -> int:
        return int(self.params.get("emaFast", 20))

    @property
    def ema_mid(self) -> int:
        return int(self.params.get("emaMid", 50))

    @property
    def ema_slow(self) -> int:
        return int(self.params.get("emaSlow", 200))

    @property
    def vwap_period(self) -> int:
        return int(self.params.get("vwapPeriod", 20))

    @property
    def atr_period(self) -> int:
        return int(self.params.get("atrPeriod", 14))

    @property
    def rsi_period(self) -> int:
        return int(self.params.get("rsiPeriod", 14))

    @property
    def volume_ma_period(self) -> int:
        return int(self.params.get("volumeMaPeriod", 20))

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
    def rsi_threshold(self) -> float:
        return float(self.params.get("rsiThreshold", 50))

    @property
    def position_size(self) -> float:
        return float(self.params.get("positionSize", 0.1))

    # -- Required bar count --

    @property
    def min_bars(self) -> int:
        """Minimum number of bars needed to compute all indicators."""
        return max(self.ema_slow, self.volume_ma_period, self.atr_period + 1) + 5

    # -- Indicator computation --

    def compute_indicators(self, bars: list[KlineBar]) -> dict[str, list[float]]:
        """Compute all indicators for the bar series."""
        closes = [b.close for b in bars]
        ema_fast = ema(closes, self.ema_fast)
        ema_mid = ema(closes, self.ema_mid)
        ema_slow = ema(closes, self.ema_slow)
        vwap = calc_vwap(bars, self.vwap_period)
        atr = calc_atr(bars, self.atr_period)
        rsi = calc_rsi(closes, self.rsi_period)
        vol_ma = sma([b.volume for b in bars], self.volume_ma_period)
        return {
            "ema_fast": ema_fast,
            "ema_mid": ema_mid,
            "ema_slow": ema_slow,
            "vwap": vwap,
            "atr": atr,
            "rsi": rsi,
            "volume_ma": vol_ma,
            "closes": closes,
        }

    # -- Entry signal --

    def check_entry(self, bars: list[KlineBar], ind: dict[str, list[float]]) -> StrategySignal:
        """Check for long entry signal at the latest bar.

        Conditions:
          1. Close > EMA200 (major uptrend)
          2. EMA50 > EMA200 (mid-term uptrend)
          3. Price pulled back to EMA20 / EMA50 / VWAP
          4. Current bar reclaims EMA20 or VWAP
          5. RSI > 50
          6. Volume > 20-bar average
          7. Stop-loss distance within risk limits
          8. Risk/reward >= 1.5
        """
        signal = StrategySignal()
        n = len(bars)
        if n < self.min_bars:
            return signal

        i = n - 1  # latest bar index
        close = ind["closes"][i]
        ema_f = ind["ema_fast"][i]
        ema_m = ind["ema_mid"][i]
        ema_s = ind["ema_slow"][i]
        vwap_val = ind["vwap"][i]
        atr_val = ind["atr"][i]
        rsi_val = ind["rsi"][i]
        vol = bars[i].volume
        vol_avg = ind["volume_ma"][i]

        # Guard: all indicators must be computed
        if ema_s == 0 or atr_val == 0 or vol_avg == 0:
            return signal

        # Condition 1: Close > EMA200
        if close <= ema_s:
            return signal
        signal.reasons.append(f"收盘价 {close:.2f} > EMA{self.ema_slow} {ema_s:.2f}")

        # Condition 2: EMA50 > EMA200
        if ema_m <= ema_s:
            return signal
        signal.reasons.append(f"EMA{self.ema_mid} {ema_m:.2f} > EMA{self.ema_slow} {ema_s:.2f}")

        # Condition 3: Price pulled back to EMA20 / EMA50 / VWAP
        # Previous low touched at least one of the support levels
        prev_low = bars[i - 1].low if i > 0 else close
        touched_ema_f = prev_low <= ema_f
        touched_ema_m = prev_low <= ema_m
        touched_vwap = prev_low <= vwap_val
        if not (touched_ema_f or touched_ema_m or touched_vwap):
            return signal
        supports = []
        if touched_ema_f:
            supports.append(f"EMA{self.ema_fast}")
        if touched_ema_m:
            supports.append(f"EMA{self.ema_mid}")
        if touched_vwap:
            supports.append("VWAP")
        signal.reasons.append(f"回踩支撑位: {', '.join(supports)}")

        # Condition 4: Current bar reclaims EMA20 or VWAP
        reclaimed_ema_f = close >= ema_f
        reclaimed_vwap = close >= vwap_val
        if not (reclaimed_ema_f or reclaimed_vwap):
            return signal
        reclaimed = []
        if reclaimed_ema_f:
            reclaimed.append(f"EMA{self.ema_fast}")
        if reclaimed_vwap:
            reclaimed.append("VWAP")
        signal.reasons.append(f"重新站上: {', '.join(reclaimed)}")

        # Condition 5: RSI > threshold
        if rsi_val <= self.rsi_threshold:
            return signal
        signal.reasons.append(f"RSI {rsi_val:.1f} > {self.rsi_threshold}")

        # Condition 6: Volume > average
        if vol <= vol_avg:
            return signal
        signal.reasons.append(f"放量确认: 成交量 {vol:.0f} > 均量 {vol_avg:.0f}")

        # Calculate stop-loss and take-profit
        stop_loss = close - atr_val * self.atr_stop_mult
        take_profit = close + atr_val * self.atr_take_mult
        risk = close - stop_loss
        reward = take_profit - close

        # Condition 7: Stop-loss distance reasonable
        if risk <= 0:
            return signal

        # Condition 8: Risk/reward ratio
        rr_ratio = reward / risk
        if rr_ratio < self.min_risk_reward:
            return signal
        signal.reasons.append(f"盈亏比 {rr_ratio:.2f} >= {self.min_risk_reward}")

        signal.signal = "long"
        signal.stop_loss = stop_loss
        signal.take_profit = take_profit
        return signal

    # -- Exit signal --

    def check_exit(
        self,
        bars: list[KlineBar],
        ind: dict[str, list[float]],
        entry_price: float,
        stop_loss: float,
        take_profit: float,
        position_side: str = "long",
    ) -> StrategySignal:
        """Check exit conditions for an open position.

        Conditions:
          1. Stop-loss hit (ATR-based)
          2. Take-profit hit
          3. Close < EMA50 (trend weakening)
        """
        signal = StrategySignal()
        n = len(bars)
        if n == 0:
            return signal

        i = n - 1
        close = ind["closes"][i]
        ema_m = ind["ema_mid"][i]

        if position_side == "long":
            # Condition 1: Stop-loss
            if close <= stop_loss:
                signal.signal = "short"  # sell to close
                signal.reasons.append(f"触发止损: 价格 {close:.2f} <= 止损 {stop_loss:.2f}")
                return signal

            # Condition 2: Take-profit
            if close >= take_profit:
                signal.signal = "short"
                signal.reasons.append(f"触发止盈: 价格 {close:.2f} >= 止盈 {take_profit:.2f}")
                return signal

            # Condition 3: Close < EMA50
            if ema_m > 0 and close < ema_m:
                signal.signal = "short"
                signal.reasons.append(f"趋势减弱: 收盘价 {close:.2f} < EMA{self.ema_mid} {ema_m:.2f}")
                return signal

        return signal

    # -- Generate order intent --

    def generate_order_intent(
        self,
        bars: list[KlineBar],
        account_id: str,
        symbol: str,
        strategy_id: str | None = None,
        balance: float = 100000.0,
    ) -> dict[str, Any] | None:
        """Generate an order intent dict (to be passed to ExecutionService).

        Returns None if no signal.
        """
        ind = self.compute_indicators(bars)
        entry_signal = self.check_entry(bars, ind)

        if entry_signal.signal != "long":
            return None

        close = bars[-1].close
        # Position sizing: risk position_size% of equity per trade
        position_value = balance * self.position_size
        quantity = position_value / close if close > 0 else 0

        if quantity <= 0:
            return None

        return {
            "account_id": account_id,
            "symbol": symbol,
            "side": "buy",
            "order_type": "market",
            "quantity": round(quantity, 8),
            "price": None,
            "strategy_id": strategy_id,
            "stop_loss": round(entry_signal.stop_loss, 4),
            "take_profit": round(entry_signal.take_profit, 4),
            "risk_reward_ratio": round(
                (entry_signal.take_profit - close) / (close - entry_signal.stop_loss), 2
            ) if (close - entry_signal.stop_loss) > 0 else 0,
            "reasons": entry_signal.reasons,
            "is_paper": True,  # Default to paper, execution engine decides
        }
