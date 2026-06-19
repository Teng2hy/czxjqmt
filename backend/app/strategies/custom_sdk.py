"""Custom strategy SDK — Base class and helpers for user-authored strategies."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

class SignalSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


@dataclass
class OrderIntent:
    """An order intention produced by a strategy signal."""
    symbol: str
    side: SignalSide
    order_type: OrderType = OrderType.MARKET
    amount: float = 0.0
    price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class PositionInfo:
    """Current position snapshot visible to the strategy."""
    symbol: str
    side: str
    amount: float
    entry_price: float
    unrealized_pnl: float = 0.0
    leverage: int = 1


@dataclass
class BarData:
    """Single OHLCV bar."""
    timestamp: float
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class IndicatorResult:
    """Result from a technical indicator calculation."""
    name: str
    values: list[float] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Base Strategy class
# ---------------------------------------------------------------------------

class BaseStrategy:
    """Base class for all user-authored strategies.

    Subclass this and implement at minimum ``on_bar()``.
    Available helper methods:
      - log(msg): emit a strategy log message
      - emit_signal(intent): produce a trade signal
      - get_position(symbol): query current position
      - indicator(name, **kwargs): compute a technical indicator

    Forbidden operations (enforced by sandbox):
      - File I/O (open, os, pathlib)
      - Network access (socket, requests, urllib)
      - Subprocess (subprocess, os.system)
      - Import of non-whitelisted modules
    """

    # Metadata — override in subclass
    STRATEGY_NAME: str = "Unnamed Strategy"
    STRATEGY_DESCRIPTION: str = ""
    STRATEGY_VERSION: str = "1.0.0"

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        self.params = params or {}
        self._signals: list[OrderIntent] = []
        self._logs: list[str] = []
        self._positions: dict[str, PositionInfo] = {}
        self._bars: list[BarData] = []

    # -- Lifecycle hooks --

    def on_init(self) -> None:
        """Called once before the first bar. Override to perform setup."""
        pass

    def on_bar(self, bar: BarData) -> None:
        """Called on each new bar. Override this to implement strategy logic."""
        raise NotImplementedError("Subclass must implement on_bar()")

    def on_stop(self) -> None:
        """Called when the strategy is stopped. Override for cleanup."""
        pass

    # -- Helper APIs --

    def log(self, msg: str) -> None:
        """Emit a log message from the strategy."""
        self._logs.append(msg)
        logger.info(f"[{self.STRATEGY_NAME}] {msg}")

    def emit_signal(self, intent: OrderIntent) -> None:
        """Produce a trade signal (order intent)."""
        self._signals.append(intent)
        self.log(f"Signal: {intent.side.value} {intent.amount} {intent.symbol} @ {intent.price or 'market'}")

    def get_position(self, symbol: str) -> PositionInfo | None:
        """Query current position for a symbol."""
        return self._positions.get(symbol)

    def set_positions(self, positions: dict[str, PositionInfo]) -> None:
        """Set position data (called by the engine before each bar)."""
        self._positions = positions

    def set_bars(self, bars: list[BarData]) -> None:
        """Set historical bar data (called by the engine)."""
        self._bars = bars

    @property
    def bars(self) -> list[BarData]:
        """Access historical bar data."""
        return self._bars

    @property
    def last_bar(self) -> BarData | None:
        """Get the most recent bar."""
        return self._bars[-1] if self._bars else None

    # -- Indicator helpers --

    def sma(self, period: int, source: str = "close") -> list[float]:
        """Simple Moving Average."""
        if len(self._bars) < period:
            return []
        src = [getattr(b, source) for b in self._bars]
        result = []
        for i in range(period - 1, len(src)):
            result.append(sum(src[i - period + 1 : i + 1]) / period)
        return result

    def ema(self, period: int, source: str = "close") -> list[float]:
        """Exponential Moving Average."""
        if len(self._bars) < period:
            return []
        src = [getattr(b, source) for b in self._bars]
        multiplier = 2 / (period + 1)
        result = [sum(src[:period]) / period]
        for i in range(period, len(src)):
            result.append((src[i] - result[-1]) * multiplier + result[-1])
        return result

    def rsi(self, period: int = 14) -> list[float]:
        """Relative Strength Index."""
        if len(self._bars) < period + 1:
            return []
        closes = [b.close for b in self._bars]
        gains, losses = [], []
        for i in range(1, len(closes)):
            change = closes[i] - closes[i - 1]
            gains.append(max(change, 0))
            losses.append(max(-change, 0))

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        result = []
        if avg_loss == 0:
            result.append(100.0)
        else:
            result.append(100 - (100 / (1 + avg_gain / avg_loss)))

        for i in range(period, len(gains)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            if avg_loss == 0:
                result.append(100.0)
            else:
                result.append(100 - (100 / (1 + avg_gain / avg_loss)))
        return result

    def atr(self, period: int = 14) -> list[float]:
        """Average True Range."""
        if len(self._bars) < period + 1:
            return []
        trs = []
        for i in range(1, len(self._bars)):
            b, p = self._bars[i], self._bars[i - 1]
            tr = max(b.high - b.low, abs(b.high - p.close), abs(b.low - p.close))
            trs.append(tr)
        result = [sum(trs[:period]) / period]
        for i in range(period, len(trs)):
            result.append((result[-1] * (period - 1) + trs[i]) / period)
        return result

    def bollinger_bands(self, period: int = 20, std_dev: float = 2.0) -> tuple[list[float], list[float], list[float]]:
        """Bollinger Bands (middle, upper, lower)."""
        ma = self.sma(period)
        if not ma:
            return [], [], []
        closes = [b.close for b in self._bars]
        upper, lower = [], []
        offset = period - 1
        for i, m in enumerate(ma):
            window = closes[offset + i - period + 1 : offset + i + 1]
            variance = sum((c - m) ** 2 for c in window) / period
            sd = variance ** 0.5 * std_dev
            upper.append(m + sd)
            lower.append(m - sd)
        return ma, upper, lower

    def macd(self, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[list[float], list[float], list[float]]:
        """MACD (macd_line, signal_line, histogram)."""
        fast_ema = self.ema(fast)
        slow_ema = self.ema(slow)
        if len(fast_ema) < len(slow_ema):
            return [], [], []
        offset = len(fast_ema) - len(slow_ema)
        macd_line = [f - s for f, s in zip(fast_ema[offset:], slow_ema)]
        if len(macd_line) < signal:
            return macd_line, [], []
        sig = [sum(macd_line[:signal]) / signal]
        mult = 2 / (signal + 1)
        for i in range(signal, len(macd_line)):
            sig.append((macd_line[i] - sig[-1]) * mult + sig[-1])
        offset2 = len(macd_line) - len(sig)
        hist = [m - s for m, s in zip(macd_line[offset2:], sig)]
        return macd_line[offset2:], sig, hist

    # -- State extraction --

    def get_signals(self) -> list[OrderIntent]:
        """Get and clear accumulated signals."""
        signals = self._signals.copy()
        self._signals.clear()
        return signals

    def get_logs(self) -> list[str]:
        """Get and clear accumulated logs."""
        logs = self._logs.copy()
        self._logs.clear()
        return logs


# ---------------------------------------------------------------------------
# Sandbox executor
# ---------------------------------------------------------------------------

# Modules allowed in strategy code
_SAFE_MODULES: set[str] = {
    "math", "statistics", "datetime", "decimal", "fractions",
    "itertools", "collections", "functools", "operator",
    "typing", "dataclasses", "enum",
}

# Builtins that are forbidden
_FORBIDDEN_BUILTINS: set[str] = {
    "exec", "eval", "compile", "__import__", "open",
    "globals", "locals", "vars", "dir", "getattr",
    "setattr", "delattr", "breakpoint",
}

# String patterns that are forbidden in code
_FORBIDDEN_PATTERNS: list[str] = [
    "import os", "from os", "import sys", "from sys",
    "import subprocess", "from subprocess",
    "import socket", "from socket",
    "import requests", "from requests",
    "import urllib", "from urllib",
    "import http", "from http",
    "import shutil", "from shutil",
    "import pathlib", "from pathlib",
    "import ctypes", "from ctypes",
    "import signal", "from signal",
    "__builtins__", "__class__", "__subclasses__",
]


def validate_strategy_code(code: str) -> list[str]:
    """Validate strategy code for security issues. Returns list of errors."""
    errors: list[str] = []

    # Check forbidden patterns
    for pattern in _FORBIDDEN_PATTERNS:
        if pattern in code:
            errors.append(f"Forbidden import/access: {pattern}")

    # Check for forbidden builtins
    for builtin in _FORBIDDEN_BUILTINS:
        if builtin + "(" in code:
            errors.append(f"Forbidden builtin: {builtin}")

    # Check for class definitions (must inherit BaseStrategy)
    if "class " in code and "BaseStrategy" not in code:
        errors.append("Strategy class must inherit from BaseStrategy")

    # Check for on_bar implementation
    if "def on_bar" not in code:
        errors.append("Strategy must implement on_bar() method")

    return errors


def execute_strategy_sandbox(
    strategy_code: str,
    params: dict[str, Any] | None = None,
    bars: list[dict[str, Any]] | None = None,
    positions: dict[str, dict[str, Any]] | None = None,
    timeout: int = 30,
) -> dict[str, Any]:
    """Execute a strategy in a restricted sandbox environment.

    Returns dict with:
      - signals: list of OrderIntent dicts
      - logs: list of log strings
      - errors: list of error strings
      - execution_time_ms: float
    """
    import time

    # First, validate the code
    validation_errors = validate_strategy_code(strategy_code)
    if validation_errors:
        return {"signals": [], "logs": [], "errors": validation_errors, "execution_time_ms": 0}

    start_time = time.monotonic()

    # Build restricted globals
    safe_builtins = {
        k: v for k, v in __builtins__.items()  # type: ignore[attr-defined]
        if k not in _FORBIDDEN_BUILTINS
    } if isinstance(__builtins__, dict) else {}

    # Add safe modules to globals
    safe_globals: dict[str, Any] = {"__builtins__": safe_builtins}

    try:
        import math
        import statistics
        import datetime as dt
        from decimal import Decimal
        from collections import defaultdict, deque
        safe_globals.update({
            "math": math,
            "statistics": statistics,
            "datetime": dt,
            "Decimal": Decimal,
            "defaultdict": defaultdict,
            "deque": deque,
            "BaseStrategy": BaseStrategy,
            "SignalSide": SignalSide,
            "OrderType": OrderType,
            "OrderIntent": OrderIntent,
            "BarData": BarData,
            "PositionInfo": PositionInfo,
        })

        # Execute strategy code to get the class
        exec(strategy_code, safe_globals)  # noqa: S102 — validated above

        # Find the strategy class (first subclass of BaseStrategy)
        strategy_class = None
        for obj in safe_globals.values():
            if isinstance(obj, type) and issubclass(obj, BaseStrategy) and obj is not BaseStrategy:
                strategy_class = obj
                break

        if strategy_class is None:
            return {
                "signals": [], "logs": [],
                "errors": ["No BaseStrategy subclass found in code"],
                "execution_time_ms": (time.monotonic() - start_time) * 1000,
            }

        # Instantiate and run
        strategy = strategy_class(params=params)

        # Set bar data
        if bars:
            bar_objects = [
                BarData(
                    timestamp=b.get("timestamp", 0),
                    open=b.get("open", 0),
                    high=b.get("high", 0),
                    low=b.get("low", 0),
                    close=b.get("close", 0),
                    volume=b.get("volume", 0),
                ) for b in bars
            ]
            strategy.set_bars(bar_objects)

        # Set positions
        if positions:
            pos_objects = {
                sym: PositionInfo(
                    symbol=sym,
                    side=p.get("side", ""),
                    amount=p.get("amount", 0),
                    entry_price=p.get("entry_price", 0),
                    unrealized_pnl=p.get("unrealized_pnl", 0),
                    leverage=p.get("leverage", 1),
                ) for sym, p in positions.items()
            }
            strategy.set_positions(pos_objects)

        # Run lifecycle
        strategy.on_init()
        if strategy.last_bar:
            strategy.on_bar(strategy.last_bar)
        strategy.on_stop()

        # Collect results
        signals = [
            {
                "symbol": s.symbol,
                "side": s.side.value,
                "order_type": s.order_type.value,
                "amount": s.amount,
                "price": s.price,
                "stop_loss": s.stop_loss,
                "take_profit": s.take_profit,
                "params": s.params,
            }
            for s in strategy.get_signals()
        ]
        logs = strategy.get_logs()
        elapsed = (time.monotonic() - start_time) * 1000

        return {"signals": signals, "logs": logs, "errors": [], "execution_time_ms": elapsed}

    except Exception as e:
        elapsed = (time.monotonic() - start_time) * 1000
        return {
            "signals": [], "logs": [],
            "errors": [f"Execution error: {type(e).__name__}: {e}"],
            "execution_time_ms": elapsed,
        }
