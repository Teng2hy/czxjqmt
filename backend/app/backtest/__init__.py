"""Backtest engine — K-line replay with strategy signal simulation."""
from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class KlineBar:
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class BacktestTrade:
    entry_bar: int
    exit_bar: int
    side: str
    entry_price: float
    exit_price: float
    quantity: float
    pnl: float


@dataclass
class BacktestStats:
    total_return: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    sharpe_ratio: float | None
    total_trades: int
    initial_capital: float
    final_capital: float


class BacktestEngine:
    """Historical K-line backtester.

    Simulates strategy signals on historical data and computes performance
    metrics: total return, max drawdown, win rate, profit factor, Sharpe ratio.
    """

    def run(
        self,
        klines: list[KlineBar],
        strategy_type: str,
        params: dict[str, Any] | None = None,
        initial_capital: float = 10000.0,
    ) -> BacktestStats:
        """Run backtest on the given kline data."""
        p = params or {}
        capital = initial_capital
        peak_capital = capital
        max_dd = 0.0
        trades: list[BacktestTrade] = []

        position: dict[str, Any] | None = None

        # Simple signal simulation based on strategy type
        for i in range(1, len(klines)):
            bar = klines[i]
            prev = klines[i - 1]

            signal = self._generate_signal(strategy_type, prev, bar, p, i)

            if signal == "buy" and position is None:
                qty = (capital * 0.95) / bar.close
                position = {
                    "entry_bar": i,
                    "side": "long",
                    "entry_price": bar.close,
                    "quantity": qty,
                }

            elif signal == "sell" and position is not None:
                pnl = (bar.close - position["entry_price"]) * position["quantity"]
                capital += pnl
                trades.append(BacktestTrade(
                    entry_bar=position["entry_bar"],
                    exit_bar=i,
                    side=position["side"],
                    entry_price=position["entry_price"],
                    exit_price=bar.close,
                    quantity=position["quantity"],
                    pnl=pnl,
                ))
                position = None

            # Track drawdown
            if capital > peak_capital:
                peak_capital = capital
            dd = (peak_capital - capital) / peak_capital if peak_capital > 0 else 0
            if dd > max_dd:
                max_dd = dd

        # Close any open position at last bar
        if position is not None and klines:
            last_close = klines[-1].close
            pnl = (last_close - position["entry_price"]) * position["quantity"]
            capital += pnl
            trades.append(BacktestTrade(
                entry_bar=position["entry_bar"],
                exit_bar=len(klines) - 1,
                side=position["side"],
                entry_price=position["entry_price"],
                exit_price=last_close,
                quantity=position["quantity"],
                pnl=pnl,
            ))

        return self._compute_stats(trades, initial_capital, capital, max_dd)

    def _generate_signal(
        self, strategy_type: str, prev: KlineBar, curr: KlineBar,
        params: dict[str, Any], bar_index: int,
    ) -> str:
        """Generate a simulated trading signal."""
        if strategy_type == "grid":
            grid_count = params.get("gridCount", 10)
            lower = params.get("lowerPrice", curr.close * 0.95)
            upper = params.get("upperPrice", curr.close * 1.05)
            step = (upper - lower) / grid_count if grid_count > 0 else 1
            level = int((curr.close - lower) / step) if step > 0 else 0
            if level % 2 == 0:
                return "buy"
            return "sell"

        elif strategy_type == "macd":
            # Simulate: buy when price moves up, sell when down
            if curr.close > prev.close and prev.close > prev.open:
                return "buy"
            if curr.close < prev.close and prev.close < prev.open:
                return "sell"

        elif strategy_type == "bollinger":
            mid = (prev.high + prev.low) / 2
            if curr.close < mid - (prev.high - prev.low) * 0.5:
                return "buy"
            if curr.close > mid + (prev.high - prev.low) * 0.5:
                return "sell"

        elif strategy_type == "rsi":
            change = curr.close - prev.close
            if change < 0 and abs(change) > prev.close * 0.01:
                return "buy"
            if change > 0 and abs(change) > prev.close * 0.01:
                return "sell"

        elif strategy_type == "ma_cross":
            if curr.close > prev.close and prev.close < prev.open:
                return "buy"
            if curr.close < prev.close and prev.close > prev.open:
                return "sell"

        return "hold"

    def _compute_stats(
        self, trades: list[BacktestTrade], initial: float, final: float, max_dd: float,
    ) -> BacktestStats:
        if not trades:
            return BacktestStats(
                total_return=0, max_drawdown=0, win_rate=0,
                profit_factor=0, sharpe_ratio=None, total_trades=0,
                initial_capital=initial, final_capital=initial,
            )

        wins = [t for t in trades if t.pnl > 0]
        losses = [t for t in trades if t.pnl <= 0]
        total_win = sum(t.pnl for t in wins)
        total_loss = abs(sum(t.pnl for t in losses))

        win_rate = len(wins) / len(trades)
        profit_factor = total_win / total_loss if total_loss > 0 else float("inf")
        total_return = (final - initial) / initial

        # Sharpe approximation
        if len(trades) > 1:
            returns = [t.pnl for t in trades]
            avg_ret = sum(returns) / len(returns)
            variance = sum((r - avg_ret) ** 2 for r in returns) / (len(returns) - 1)
            std_dev = variance ** 0.5
            sharpe = (avg_ret / std_dev) * (252 ** 0.5) if std_dev > 0 else None
        else:
            sharpe = None

        return BacktestStats(
            total_return=round(total_return, 4),
            max_drawdown=round(max_dd, 4),
            win_rate=round(win_rate, 4),
            profit_factor=round(profit_factor, 4),
            sharpe_ratio=round(sharpe, 4) if sharpe is not None else None,
            total_trades=len(trades),
            initial_capital=initial,
            final_capital=round(final, 2),
        )
