"""定投策略模板"""
from __future__ import annotations

from typing import Any
from datetime import datetime

from app.strategies import StrategyTemplate, StrategySignal


class DcaStrategy(StrategyTemplate):
    """定投策略 — 定期定额/智能定投

    参数:
        amount_per_period: 每期投入金额 (USDT)
        period: 投资周期 daily/weekly/biweekly/monthly
        smart_dca: 是否启用智能定投 (估值低时多投)
        low_rsi_threshold: 低RSI阈值(智能定投) (默认35)
        high_rsi_threshold: 高RSI阈值(智能定投) (默认70)
        low_amount_multiplier: 低估值时金额倍数 (默认1.5)
        high_amount_multiplier: 高估值时金额倍数 (默认0.5)
        max_single_amount: 单次最大投入金额 (默认1000)
        take_profit_pct: 止盈百分比 (默认0=不止盈)
    """

    name = "定投策略"
    description = "定期定额/智能定投，估值低时多投"
    strategy_type = "dca"

    DEFAULT_PARAMS = {
        "amount_per_period": 100,
        "period": "weekly",
        "smart_dca": False,
        "low_rsi_threshold": 35,
        "high_rsi_threshold": 70,
        "low_amount_multiplier": 1.5,
        "high_amount_multiplier": 0.5,
        "max_single_amount": 1000,
        "take_profit_pct": 0,
    }

    # 周期映射到K线数量
    PERIOD_MAP = {
        "daily": 1,
        "weekly": 7,
        "biweekly": 14,
        "monthly": 30,
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bars_since_last_invest = 0
        self.total_invested = 0.0
        self.total_amount = 0.0
        self.invest_count = 0

    def on_bar(self, bar: dict) -> list[StrategySignal]:
        signals = []
        params = {**self.DEFAULT_PARAMS, **self.params}

        close = bar.get("close", 0)
        if close <= 0:
            return signals

        self.bars_since_last_invest += 1

        # 检查是否到投资周期
        period_bars = self.PERIOD_MAP.get(params["period"], 7)
        if self.bars_since_last_invest < period_bars:
            return signals

        # 计算投资金额
        amount = params["amount_per_period"]

        # 智能定投：根据RSI调整
        if params["smart_dca"] and "rsi_14" in bar:
            rsi = bar["rsi_14"]
            if rsi < params["low_rsi_threshold"]:
                amount *= params["low_amount_multiplier"]
            elif rsi > params["high_rsi_threshold"]:
                amount *= params["high_amount_multiplier"]

        # 限制最大金额
        amount = min(amount, params["max_single_amount"])

        # 执行定投
        qty = amount / close
        signals.append(StrategySignal(
            action="buy",
            symbol=bar.get("symbol", ""),
            amount=qty,
            price=close,
            reason=f"定投买入(第{self.invest_count + 1}期, {params['period']})",
        ))

        self.total_invested += amount
        self.total_amount += qty
        self.invest_count += 1
        self.bars_since_last_invest = 0

        # 止盈检查
        if params["take_profit_pct"] > 0 and self.total_invested > 0:
            current_value = self.total_amount * close
            pnl_pct = (current_value - self.total_invested) / self.total_invested * 100
            if pnl_pct >= params["take_profit_pct"]:
                signals.append(StrategySignal(
                    action="sell",
                    symbol=bar.get("symbol", ""),
                    amount=self.total_amount,
                    price=close,
                    reason=f"定投止盈(pnl={pnl_pct:.2f}%)",
                ))
                self.total_invested = 0
                self.total_amount = 0

        return signals

    def get_stats(self) -> dict:
        return {
            "total_invested": self.total_invested,
            "total_amount": self.total_amount,
            "invest_count": self.invest_count,
        }
