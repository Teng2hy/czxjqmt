"""套利策略基础模板 — 期现套利 / 跨交易所套利"""
from __future__ import annotations

from typing import Any

from app.strategies import StrategyTemplate, StrategySignal


class ArbitrageStrategy(StrategyTemplate):
    """套利策略基础 — 期现套利 / 跨交易所价差套利

    参数:
        arbitrage_type: 套利类型 spot_futures(期现) / cross_exchange(跨交易所)
        min_spread_pct: 最小价差百分比 (默认0.3%)
        take_profit_pct: 止盈百分比 (默认0.1%)
        max_position: 最大持仓金额 (默认5000)
        hedge_ratio: 对冲比例 (默认1.0)
        entry_timeout: 入场超时秒数 (默认30)
    """

    name = "套利策略"
    description = "期现套利/跨交易所价差套利基础框架"
    strategy_type = "arbitrage"

    DEFAULT_PARAMS = {
        "arbitrage_type": "spot_futures",
        "min_spread_pct": 0.3,
        "take_profit_pct": 0.1,
        "max_position": 5000,
        "hedge_ratio": 1.0,
        "entry_timeout": 30,
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.in_position = False
        self.entry_spread = 0.0
        self.position_amount = 0.0
        self.long_price = 0.0
        self.short_price = 0.0

    def on_bar(self, bar: dict) -> list[StrategySignal]:
        signals = []
        params = {**self.DEFAULT_PARAMS, **self.params}

        close = bar.get("close", 0)
        futures_price = bar.get("futures_close", close)  # 合约价格
        if close <= 0:
            return signals

        # 计算价差
        if params["arbitrage_type"] == "spot_futures":
            spread_pct = (futures_price - close) / close * 100
        else:
            # 跨交易所 — 需要外部提供另一个交易所价格
            other_price = bar.get("other_exchange_close", close)
            spread_pct = (other_price - close) / close * 100

        # 已持仓 — 检查止盈
        if self.in_position:
            current_spread = spread_pct
            if abs(current_spread) <= params["take_profit_pct"]:
                # 价差收敛 — 平仓止盈
                signals.append(StrategySignal(
                    action="sell",
                    symbol=bar.get("symbol", ""),
                    amount=self.position_amount,
                    price=close,
                    reason=f"套利止盈(spread={current_spread:.4f}%)",
                ))
                signals.append(StrategySignal(
                    action="buy" if self.entry_spread > 0 else "sell",
                    symbol=bar.get("symbol", ""),
                    amount=self.position_amount * params["hedge_ratio"],
                    price=futures_price,
                    reason="套利对冲平仓",
                ))
                self._reset()
            return signals

        # 未持仓 — 检查入场条件
        if abs(spread_pct) >= params["min_spread_pct"]:
            # 价差足够大 — 开仓
            amount = min(params["max_position"] / close, params["max_position"] / futures_price)

            if spread_pct > 0:
                # 正价差: 买现货 + 卖合约
                signals.append(StrategySignal(
                    action="buy",
                    symbol=bar.get("symbol", ""),
                    amount=amount,
                    price=close,
                    reason=f"套利开仓-买入现货(spread={spread_pct:.4f}%)",
                ))
                signals.append(StrategySignal(
                    action="sell",
                    symbol=bar.get("symbol", ""),
                    amount=amount * params["hedge_ratio"],
                    price=futures_price,
                    reason="套利开仓-卖出合约",
                ))
            else:
                # 反价差: 卖现货 + 买合约
                signals.append(StrategySignal(
                    action="sell",
                    symbol=bar.get("symbol", ""),
                    amount=amount,
                    price=close,
                    reason=f"套利开仓-卖出现货(spread={spread_pct:.4f}%)",
                ))
                signals.append(StrategySignal(
                    action="buy",
                    symbol=bar.get("symbol", ""),
                    amount=amount * params["hedge_ratio"],
                    price=futures_price,
                    reason="套利开仓-买入合约",
                ))

            self.in_position = True
            self.entry_spread = spread_pct
            self.position_amount = amount
            self.long_price = close
            self.short_price = futures_price

        return signals

    def _reset(self):
        self.in_position = False
        self.entry_spread = 0.0
        self.position_amount = 0.0
        self.long_price = 0.0
        self.short_price = 0.0
