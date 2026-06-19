"""马丁格尔策略模板"""
from __future__ import annotations

from typing import Any

from app.strategies import StrategyTemplate, StrategySignal, StrategyOrder


class MartingaleStrategy(StrategyTemplate):
    """马丁格尔策略 — 亏损加倍加仓，盈利回到初始仓位

    参数:
        initial_amount: 初始下单金额 (USDT)
        max_layers: 最大加仓层数 (默认5)
        multiplier: 加仓倍数 (默认2.0)
        take_profit_pct: 止盈百分比 (默认1.5%)
        base_stop_loss_pct: 基础止损百分比 (默认3%)
        direction: 方向 long/short (默认long)
    """

    name = "马丁格尔策略"
    description = "亏损加倍加仓，盈利回到初始仓位"
    strategy_type = "martingale"

    DEFAULT_PARAMS = {
        "initial_amount": 100,
        "max_layers": 5,
        "multiplier": 2.0,
        "take_profit_pct": 1.5,
        "base_stop_loss_pct": 3.0,
        "direction": "long",
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.current_layer = 0
        self.entry_price = 0.0
        self.total_cost = 0.0
        self.total_amount = 0.0

    def on_bar(self, bar: dict) -> list[StrategySignal]:
        signals = []
        params = {**self.DEFAULT_PARAMS, **self.params}

        close = bar.get("close", 0)
        if close <= 0:
            return signals

        direction = params["direction"]
        take_profit_pct = params["take_profit_pct"]
        base_stop_loss_pct = params["base_stop_loss_pct"]

        # 首次开仓
        if self.current_layer == 0:
            self.current_layer = 1
            self.entry_price = close
            self.total_cost = params["initial_amount"]
            self.total_amount = params["initial_amount"] / close
            signals.append(StrategySignal(
                action="buy" if direction == "long" else "sell",
                symbol=bar.get("symbol", ""),
                amount=self.total_amount,
                price=close,
                reason=f"马丁格尔第{self.current_layer}层开仓",
            ))
            return signals

        # 止盈检查
        if direction == "long":
            pnl_pct = (close - self.entry_price) / self.entry_price * 100
        else:
            pnl_pct = (self.entry_price - close) / self.entry_price * 100

        if pnl_pct >= take_profit_pct:
            # 止盈 — 全部平仓，重置
            signals.append(StrategySignal(
                action="sell" if direction == "long" else "buy",
                symbol=bar.get("symbol", ""),
                amount=self.total_amount,
                price=close,
                reason=f"马丁格尔止盈(pnl={pnl_pct:.2f}%)",
            ))
            self._reset()
            return signals

        # 止损 — 加仓
        stop_pct = base_stop_loss_pct * (1 + (self.current_layer - 1) * 0.5)
        if pnl_pct <= -stop_pct and self.current_layer < params["max_layers"]:
            self.current_layer += 1
            add_amount = params["initial_amount"] * (params["multiplier"] ** (self.current_layer - 1))
            add_qty = add_amount / close
            self.total_cost += add_amount
            self.total_amount += add_qty
            self.entry_price = self.total_cost / self.total_amount  # 更新均价

            signals.append(StrategySignal(
                action="buy" if direction == "long" else "sell",
                symbol=bar.get("symbol", ""),
                amount=add_qty,
                price=close,
                reason=f"马丁格尔第{self.current_layer}层加仓",
            ))

        # 最大层数止损
        if self.current_layer >= params["max_layers"] and pnl_pct <= -stop_pct:
            signals.append(StrategySignal(
                action="sell" if direction == "long" else "buy",
                symbol=bar.get("symbol", ""),
                amount=self.total_amount,
                price=close,
                reason=f"马丁格尔最大层数止损({self.current_layer}层)",
            ))
            self._reset()

        return signals

    def _reset(self):
        self.current_layer = 0
        self.entry_price = 0.0
        self.total_cost = 0.0
        self.total_amount = 0.0
