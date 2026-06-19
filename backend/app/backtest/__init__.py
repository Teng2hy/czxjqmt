"""Backtest engine — historical K-line simulation with comprehensive metrics.

Runs a strategy over historical OHLCV data and produces performance metrics:
total return, max drawdown, win rate, profit factor, Sharpe ratio,
Sortino ratio, Calmar ratio, and more.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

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
    commission: float = 0.0

    def __post_init__(self) -> None:
        if self.side == "long":
            self.pnl = (self.exit_price - self.entry_price) * self.quantity - self.commission
        else:
            self.pnl = (self.entry_price - self.exit_price) * self.quantity - self.commission


@dataclass
class DailyPnl:
    """Daily profit/loss summary."""
    date: str  # YYYY-MM-DD
    pnl: float
    trades: int
    equity: float


@dataclass
class BacktestResult:
    """Aggregated backtest output with comprehensive metrics."""
    # Basic metrics
    total_return: float = 0.0
    max_drawdown: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    sharpe_ratio: float = 0.0
    total_trades: int = 0
    initial_capital: float = 100000.0
    final_equity: float = 100000.0

    # Extended metrics
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    max_consecutive_wins: int = 0
    max_consecutive_losses: int = 0
    avg_trade_duration_bars: float = 0.0

    # Data series
    trades: list[Trade] = field(default_factory=list)
    equity_curve: list[float] = field(default_factory=list)
    drawdown_curve: list[float] = field(default_factory=list)
    daily_pnl: list[DailyPnl] = field(default_factory=list)
    pnl_distribution: list[float] = field(default_factory=list)  # Individual trade PnLs
    trade_count_by_day: dict[str, int] = field(default_factory=dict)
    trade_count_by_week: dict[str, int] = field(default_factory=dict)


@dataclass
class ParamOptimizeResult:
    """Result of parameter grid search optimization."""
    param_combination: dict
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    total_trades: int
    profit_factor: float


def run_backtest(
    klines: list[KlineBar],
    strategy_type: str,
    params: dict,
    initial_capital: float = 100000.0,
    commission_rate: float = 0.001,
) -> BacktestResult:
    """Run a backtest over historical klines with commission model.

    Args:
        klines: Historical OHLCV bars sorted by time ascending.
        strategy_type: Strategy template key.
        params: Strategy parameters.
        initial_capital: Starting balance.
        commission_rate: Commission rate per trade (default 0.1%).

    Returns:
        BacktestResult with all computed metrics.
    """
    if len(klines) < 2:
        return BacktestResult(initial_capital=initial_capital, final_equity=initial_capital)

    trades: list[Trade] = []
    equity = initial_capital
    equity_curve = [equity]
    peak_equity = equity
    max_drawdown = 0.0
    drawdown_curve = [0.0]

    position: dict | None = None

    for i in range(1, len(klines)):
        bar = klines[i]

        # Generate signals
        signal = _generate_signal(strategy_type, params, klines[: i + 1])

        # Close existing position on opposite signal
        if position and signal != position["side"]:
            exit_price = bar.close
            notional = exit_price * position["quantity"]
            commission = notional * commission_rate
            trade = Trade(
                entry_price=position["entry_price"],
                exit_price=exit_price,
                quantity=position["quantity"],
                side=position["side"],
                entry_time=position["entry_time"],
                exit_time=bar.timestamp,
                commission=commission + position.get("entry_commission", 0),
            )
            trades.append(trade)
            equity += trade.pnl
            position = None

        # Open new position
        if not position and signal:
            quantity = _calc_position_size(strategy_type, params, equity, bar.close)
            if quantity > 0:
                notional = bar.close * quantity
                entry_commission = notional * commission_rate
                position = {
                    "side": signal,
                    "entry_price": bar.close,
                    "quantity": quantity,
                    "entry_time": bar.timestamp,
                    "entry_commission": entry_commission,
                }

        # Track drawdown
        equity_curve.append(equity)
        if equity > peak_equity:
            peak_equity = equity
        dd = (peak_equity - equity) / peak_equity if peak_equity > 0 else 0
        drawdown_curve.append(dd)
        if dd > max_drawdown:
            max_drawdown = dd

    # Close any open position at last price
    if position:
        last_price = klines[-1].close
        notional = last_price * position["quantity"]
        commission = notional * commission_rate
        trade = Trade(
            entry_price=position["entry_price"],
            exit_price=last_price,
            quantity=position["quantity"],
            side=position["side"],
            entry_time=position["entry_time"],
            exit_time=klines[-1].timestamp,
            commission=commission + position.get("entry_commission", 0),
        )
        trades.append(trade)
        equity += trade.pnl
        equity_curve.append(equity)
        drawdown_curve.append(drawdown_curve[-1])

    # Compute comprehensive metrics
    return _compute_metrics(trades, equity, initial_capital, max_drawdown, equity_curve, drawdown_curve)


def run_param_optimization(
    klines: list[KlineBar],
    strategy_type: str,
    param_grid: dict[str, list[Any]],
    initial_capital: float = 100000.0,
    optimize_target: str = "sharpe_ratio",
) -> list[ParamOptimizeResult]:
    """Run parameter grid search optimization.

    Args:
        klines: Historical OHLCV bars.
        strategy_type: Strategy template key.
        param_grid: Dict of param_name -> list of values to try.
        initial_capital: Starting balance.
        optimize_target: Metric to optimize ("sharpe_ratio", "total_return", "win_rate").

    Returns:
        List of ParamOptimizeResult sorted by optimize_target descending.
    """
    # Generate all combinations
    param_names = list(param_grid.keys())
    param_values = list(param_grid.values())
    combinations = list(itertools.product(*param_values))

    results: list[ParamOptimizeResult] = []

    for combo in combinations:
        params = dict(zip(param_names, combo))
        result = run_backtest(klines, strategy_type, params, initial_capital)
        opt = ParamOptimizeResult(
            param_combination=params,
            total_return=result.total_return,
            sharpe_ratio=result.sharpe_ratio,
            max_drawdown=result.max_drawdown,
            win_rate=result.win_rate,
            total_trades=result.total_trades,
            profit_factor=result.profit_factor,
        )
        results.append(opt)

    # Sort by target metric descending
    results.sort(key=lambda r: getattr(r, optimize_target, 0), reverse=True)
    return results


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
    if len(prices) < slow_period + 1:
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
    drawdown_curve: list[float],
) -> BacktestResult:
    """Compute comprehensive performance metrics from trade list."""
    total_return = (final_equity - initial_capital) / initial_capital if initial_capital else 0

    if not trades:
        return BacktestResult(
            total_return=total_return,
            max_drawdown=max_drawdown,
            equity_curve=equity_curve,
            drawdown_curve=drawdown_curve,
            initial_capital=initial_capital,
            final_equity=final_equity,
        )

    wins = [t for t in trades if t.pnl > 0]
    losses = [t for t in trades if t.pnl <= 0]
    total_gain = sum(t.pnl for t in wins)
    total_loss = abs(sum(t.pnl for t in losses))

    win_rate = len(wins) / len(trades) if trades else 0
    profit_factor = total_gain / total_loss if total_loss > 0 else float("inf")
    avg_win = total_gain / len(wins) if wins else 0.0
    avg_loss = total_loss / len(losses) if losses else 0.0

    # Consecutive wins/losses
    max_consec_wins = 0
    max_consec_losses = 0
    current_wins = 0
    current_losses = 0
    for t in trades:
        if t.pnl > 0:
            current_wins += 1
            current_losses = 0
            max_consec_wins = max(max_consec_wins, current_wins)
        else:
            current_losses += 1
            current_wins = 0
            max_consec_losses = max(max_consec_losses, current_losses)

    # Average trade duration (in bars — approximate from timestamps)
    durations: list[float] = []
    for t in trades:
        if t.entry_time and t.exit_time:
            # Convert to bar count approximation
            dur_hours = (t.exit_time - t.entry_time).total_seconds() / 3600
            durations.append(dur_hours)
    avg_duration = sum(durations) / len(durations) if durations else 0.0

    # Sharpe ratio (annualized, assuming daily returns)
    sharpe = _calc_sharpe(equity_curve)

    # Sortino ratio (only penalize downside volatility)
    sortino = _calc_sortino(equity_curve)

    # Calmar ratio (annualized return / max drawdown)
    calmar = abs(total_return / max_drawdown) if max_drawdown > 0 else 0.0
    # Annualize return (assume ~252 trading days, data might be daily)
    if len(equity_curve) > 1:
        trading_days = len(equity_curve) - 1
        annualized_return = (1 + total_return) ** (252 / max(trading_days, 1)) - 1
        calmar = abs(annualized_return / max_drawdown) if max_drawdown > 0 else 0.0

    # PnL distribution
    pnl_distribution = [t.pnl for t in trades]

    # Daily PnL
    daily_pnl = _calc_daily_pnl(trades)

    # Trade count by day/week
    trade_count_by_day: dict[str, int] = {}
    trade_count_by_week: dict[str, int] = {}
    for t in trades:
        day_key = t.exit_time.strftime("%Y-%m-%d") if t.exit_time else "unknown"
        week_key = t.exit_time.strftime("%Y-W%W") if t.exit_time else "unknown"
        trade_count_by_day[day_key] = trade_count_by_day.get(day_key, 0) + 1
        trade_count_by_week[week_key] = trade_count_by_week.get(week_key, 0) + 1

    return BacktestResult(
        total_return=total_return,
        max_drawdown=max_drawdown,
        win_rate=win_rate,
        profit_factor=profit_factor,
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        calmar_ratio=calmar,
        avg_win=avg_win,
        avg_loss=avg_loss,
        max_consecutive_wins=max_consec_wins,
        max_consecutive_losses=max_consec_losses,
        avg_trade_duration_bars=avg_duration,
        total_trades=len(trades),
        initial_capital=initial_capital,
        final_equity=final_equity,
        trades=trades,
        equity_curve=equity_curve,
        drawdown_curve=drawdown_curve,
        daily_pnl=daily_pnl,
        pnl_distribution=pnl_distribution,
        trade_count_by_day=trade_count_by_day,
        trade_count_by_week=trade_count_by_week,
    )


def _calc_sharpe(equity_curve: list[float], risk_free_rate: float = 0.0) -> float:
    """Calculate annualized Sharpe ratio."""
    if len(equity_curve) < 2:
        return 0.0
    returns = [
        (equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1]
        for i in range(1, len(equity_curve))
        if equity_curve[i - 1] != 0
    ]
    if not returns:
        return 0.0
    avg_return = sum(returns) / len(returns) - risk_free_rate / 252
    variance = sum((r - sum(returns) / len(returns)) ** 2 for r in returns) / len(returns)
    std_return = variance**0.5
    return (avg_return / std_return) * (252**0.5) if std_return > 0 else 0.0


def _calc_sortino(equity_curve: list[float], risk_free_rate: float = 0.0) -> float:
    """Calculate annualized Sortino ratio (only downside deviation)."""
    if len(equity_curve) < 2:
        return 0.0
    returns = [
        (equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1]
        for i in range(1, len(equity_curve))
        if equity_curve[i - 1] != 0
    ]
    if not returns:
        return 0.0
    avg_return = sum(returns) / len(returns) - risk_free_rate / 252
    threshold = risk_free_rate / 252
    downside = [min(0, r - threshold) ** 2 for r in returns]
    downside_std = (sum(downside) / len(downside)) ** 0.5 if downside else 0.0
    return (avg_return / downside_std) * (252**0.5) if downside_std > 0 else 0.0


def _calc_daily_pnl(trades: list[Trade]) -> list[DailyPnl]:
    """Calculate daily PnL summary from trades."""
    by_date: dict[str, list[Trade]] = {}
    for t in trades:
        key = t.exit_time.strftime("%Y-%m-%d") if t.exit_time else "unknown"
        by_date.setdefault(key, []).append(t)

    result: list[DailyPnl] = []
    for date in sorted(by_date.keys()):
        day_trades = by_date[date]
        result.append(DailyPnl(
            date=date,
            pnl=sum(t.pnl for t in day_trades),
            trades=len(day_trades),
            equity=0.0,  # filled by caller if needed
        ))
    return result
