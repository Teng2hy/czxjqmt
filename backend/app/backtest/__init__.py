"""Backtest engine — historical K-line simulation.

Runs a strategy over historical OHLCV data and produces performance metrics:
total return, max drawdown, win rate, profit factor, Sharpe ratio.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

Timeframe = Literal["1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"]


@dataclass(frozen=True, slots=True)
class KlineBar:
    """Single OHLCV bar."""
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class Trade:
    """A completed trade (entry + exit)."""
    entry_price: float
    exit_price: float
    quantity: float
    side: str  # "long" | "short"
    entry_time: datetime
    exit_time: datetime
    pnl: float = 0.0

    def __post_init__(self) -> None:
        if self.side == "long":
            self.pnl = (self.exit_price - self.entry_price) * self.quantity
        else:
            self.pnl = (self.entry_price - self.exit_price) * self.quantity


@dataclass
class BacktestResult:
    """Aggregated backtest output."""
    total_return: float = 0.0
    max_drawdown: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    sharpe_ratio: float = 0.0
    total_trades: int = 0
    trades: list[Trade] = field(default_factory=list)
    equity_curve: list[float] = field(default_factory=list)


def run_backtest(
    klines: list[KlineBar],
    strategy_type: str,
    params: dict,
    initial_capital: float = 100000.0,
) -> BacktestResult:
    """Run a backtest over historical klines.

    Args:
        klines: Historical OHLCV bars sorted by time ascending.
        strategy_type: Strategy template key (grid/macd/bollinger/rsi/ma_cross).
        params: Strategy parameters.
        initial_capital: Starting balance.

    Returns:
        BacktestResult with all computed metrics.
    """
    if len(klines) < 2:
        return BacktestResult()

    trades: list[Trade] = []
    equity = initial_capital
    equity_curve = [equity]
    peak_equity = equity
    max_drawdown = 0.0

    # Simple strategy simulation based on type
    position: dict | None = None

    for i in range(1, len(klines)):
        bar = klines[i]
        prev = klines[i - 1]

        # Generate signals
        signal = _generate_signal(strategy_type, params, klines[: i + 1])

        # Close existing position on opposite signal
        if position and signal != position["side"]:
            exit_price = bar.close
            trade = Trade(
                entry_price=position["entry_price"],
                exit_price=exit_price,
                quantity=position["quantity"],
                side=position["side"],
                entry_time=position["entry_time"],
                exit_time=bar.timestamp,
            )
            trades.append(trade)
            equity += trade.pnl
            position = None

        # Open new position
        if not position and signal:
            quantity = _calc_position_size(strategy_type, params, equity, bar.close)
            position = {
                "side": signal,
                "entry_price": bar.close,
                "quantity": quantity,
                "entry_time": bar.timestamp,
            }

        # Track drawdown
        equity_curve.append(equity)
        if equity > peak_equity:
            peak_equity = equity
        dd = (peak_equity - equity) / peak_equity if peak_equity > 0 else 0
        if dd > max_drawdown:
            max_drawdown = dd

    # Close any open position at last price
    if position:
        last_price = klines[-1].close
        trade = Trade(
            entry_price=position["entry_price"],
            exit_price=last_price,
            quantity=position["quantity"],
            side=position["side"],
            entry_time=position["entry_time"],
            exit_time=klines[-1].timestamp,
        )
        trades.append(trade)
        equity += trade.pnl
        equity_curve.append(equity)

    # Compute metrics
    return _compute_metrics(trades, equity, initial_capital, max_drawdown, equity_curve)


def _generate_signal(
    strategy_type: str,
    params: dict,
    klines: list[KlineBar],
) -> str | None:
    """Generate a trading signal from the strategy. Returns 'long', 'short', or None."""
    if len(klines) < 2:
        return None

    close_prices = [k.close for k in klines]

    match strategy_type:
        case "ma_cross":
            return _signal_ma_cross(close_prices, params)
        case "macd":
            return _signal_macd(close_prices, params)
        case "rsi":
            return _signal_rsi(close_prices, params)
        case "bollinger":
            return _signal_bollinger(close_prices, params)
        case "grid":
            return _signal_grid(close_prices, params)
        case "trend_pullback_vwap_atr":
            return _signal_trend_pullback(klines, params)
        case _:
            return None


def _signal_ma_cross(prices: list[float], params: dict) -> str | None:
    fast_period = params.get("fastPeriod", 5)
    slow_period = params.get("slowPeriod", 20)
    if len(prices) < slow_period:
        return None
    fast_ma = sum(prices[-fast_period:]) / fast_period
    slow_ma = sum(prices[-slow_period:]) / slow_period
    prev_fast = sum(prices[-fast_period - 1 : -1]) / fast_period
    prev_slow = sum(prices[-slow_period - 1 : -1]) / slow_period
    if prev_fast <= prev_slow and fast_ma > slow_ma:
        return "long"
    if prev_fast >= prev_slow and fast_ma < slow_ma:
        return "short"
    return None


def _signal_macd(prices: list[float], params: dict) -> str | None:
    if len(prices) < 26:
        return None
    fast_ema = _ema(prices, params.get("fastPeriod", 12))
    slow_ema = _ema(prices, params.get("slowPeriod", 26))
    macd_line = fast_ema - slow_ema
    prev_fast = _ema(prices[:-1], params.get("fastPeriod", 12))
    prev_slow = _ema(prices[:-1], params.get("slowPeriod", 26))
    prev_macd = prev_fast - prev_slow
    if prev_macd <= 0 and macd_line > 0:
        return "long"
    if prev_macd >= 0 and macd_line < 0:
        return "short"
    return None


def _signal_rsi(prices: list[float], params: dict) -> str | None:
    period = params.get("period", 14)
    overbought = params.get("overbought", 70)
    oversold = params.get("oversold", 30)
    if len(prices) < period + 1:
        return None
    rsi = _calc_rsi(prices, period)
    if rsi < oversold:
        return "long"
    if rsi > overbought:
        return "short"
    return None


def _signal_bollinger(prices: list[float], params: dict) -> str | None:
    period = params.get("period", 20)
    if len(prices) < period:
        return None
    slice_prices = prices[-period:]
    ma = sum(slice_prices) / period
    std = (sum((p - ma) ** 2 for p in slice_prices) / period) ** 0.5
    upper = ma + 2 * std
    lower = ma - 2 * std
    if prices[-1] <= lower:
        return "long"
    if prices[-1] >= upper:
        return "short"
    return None


def _signal_grid(prices: list[float], params: dict) -> str | None:
    lower = params.get("lowerPrice", 0)
    upper = params.get("upperPrice", 0)
    if lower <= 0 or upper <= 0:
        return None
    price = prices[-1]
    grid_count = params.get("gridCount", 10)
    step = (upper - lower) / grid_count
    if step <= 0:
        return None
    grid_level = (price - lower) / step
    prev_level = (prices[-2] - lower) / step
    if grid_level < prev_level:
        return "long"
    if grid_level > prev_level:
        return "short"
    return None


def _signal_trend_pullback(klines: list[KlineBar], params: dict) -> str | None:
    """Trend Pullback VWAP ATR strategy signal for backtesting."""
    from app.strategies.trend_pullback_vwap_atr import TrendPullbackVwapAtrStrategy
    strategy = TrendPullbackVwapAtrStrategy(params)
    if len(klines) < strategy.min_bars:
        return None
    ind = strategy.compute_indicators(klines)
    sig = strategy.check_entry(klines, ind)
    return sig.signal


def _ema(prices: list[float], period: int) -> float:
    """Exponential moving average."""
    if len(prices) < period:
        return sum(prices) / len(prices) if prices else 0.0
    multiplier = 2 / (period + 1)
    ema = sum(prices[:period]) / period
    for price in prices[period:]:
        ema = (price - ema) * multiplier + ema
    return ema


def _calc_rsi(prices: list[float], period: int = 14) -> float:
    """Relative Strength Index."""
    if len(prices) < period + 1:
        return 50.0
    gains, losses = 0.0, 0.0
    for i in range(-period, 0):
        change = prices[i] - prices[i - 1]
        if change > 0:
            gains += change
        else:
            losses += abs(change)
    avg_gain = gains / period
    avg_loss = losses / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def _calc_position_size(
    strategy_type: str, params: dict, equity: float, price: float
) -> float:
    """Calculate position size based on strategy params and available equity."""
    size_pct = params.get("positionSize", 0.1)
    if strategy_type == "grid":
        total_invest = params.get("totalInvestment", 1000)
        return total_invest / price if price > 0 else 0.0
    return (equity * size_pct) / price if price > 0 else 0.0


def _compute_metrics(
    trades: list[Trade],
    final_equity: float,
    initial_capital: float,
    max_drawdown: float,
    equity_curve: list[float],
) -> BacktestResult:
    """Compute performance metrics from trade list."""
    if not trades:
        return BacktestResult(
            total_return=(final_equity - initial_capital) / initial_capital if initial_capital else 0,
            max_drawdown=max_drawdown,
            equity_curve=equity_curve,
        )

    wins = [t for t in trades if t.pnl > 0]
    losses = [t for t in trades if t.pnl <= 0]
    total_gain = sum(t.pnl for t in wins)
    total_loss = abs(sum(t.pnl for t in losses))

    win_rate = len(wins) / len(trades) if trades else 0
    profit_factor = total_gain / total_loss if total_loss > 0 else float("inf")
    total_return = (final_equity - initial_capital) / initial_capital if initial_capital else 0

    # Sharpe ratio (simplified, assuming daily bars)
    if len(equity_curve) > 1:
        returns = [
            (equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1]
            for i in range(1, len(equity_curve))
            if equity_curve[i - 1] != 0
        ]
        if returns:
            avg_return = sum(returns) / len(returns)
            variance = sum((r - avg_return) ** 2 for r in returns) / len(returns)
            std_return = variance**0.5
            sharpe = (avg_return / std_return) * (252**0.5) if std_return > 0 else 0
        else:
            sharpe = 0.0
    else:
        sharpe = 0.0

    return BacktestResult(
        total_return=total_return,
        max_drawdown=max_drawdown,
        win_rate=win_rate,
        profit_factor=profit_factor,
        sharpe_ratio=sharpe,
        total_trades=len(trades),
        trades=trades,
        equity_curve=equity_curve,
    )
