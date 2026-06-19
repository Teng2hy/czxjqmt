"""Strategy templates — parameterized strategy definitions.

Each template defines:
  - type: unique key
  - name: display name
  - description: one-line explanation
  - default_params: sensible defaults for a new strategy
  - param_schema: UI-friendly parameter definitions for form rendering
"""
from __future__ import annotations

from app.strategies.trend_pullback_vwap_atr import TrendPullbackVwapAtrStrategy, StrategySignal

__all__ = ["StrategyTemplate", "TEMPLATES", "StrategyType", "TrendPullbackVwapAtrStrategy", "StrategySignal"]

from typing import Any, Literal


# Supported strategy type keys
StrategyType = Literal[
    "grid", "macd", "bollinger", "rsi", "ma_cross",
    "trend_pullback_vwap_atr",
]


# Type alias for a parameter schema entry
ParamSchema = list[dict[str, Any]]


class StrategyTemplate:
    """A parameterized strategy template."""

    __slots__ = ("type", "name", "description", "default_params", "param_schema")

    def __init__(
        self,
        type: str,
        name: str,
        description: str,
        default_params: dict[str, Any],
        param_schema: ParamSchema,
    ) -> None:
        self.type = type
        self.name = name
        self.description = description
        self.default_params = default_params
        self.param_schema = param_schema

    def to_dict(self) -> dict[str, Any]:
        """Serialize for API response."""
        return {
            "type": self.type,
            "name": self.name,
            "description": self.description,
            "default_params": self.default_params,
            "param_schema": self.param_schema,
        }


# ---------------------------------------------------------------------------
# Built-in strategy templates
# ---------------------------------------------------------------------------

TEMPLATES: dict[str, StrategyTemplate] = {
    "grid": StrategyTemplate(
        type="grid",
        name="网格策略",
        description="在价格区间内按网格自动低买高卖，适合震荡行情",
        default_params={
            "gridCount": 10,
            "upperPrice": 0,
            "lowerPrice": 0,
            "totalInvestment": 1000,
        },
        param_schema=[
            {"key": "gridCount", "label": "网格数量", "type": "number", "default": 10, "required": True},
            {"key": "upperPrice", "label": "上限价格", "type": "number", "default": 0, "required": True},
            {"key": "lowerPrice", "label": "下限价格", "type": "number", "default": 0, "required": True},
            {"key": "totalInvestment", "label": "总投资额", "type": "number", "default": 1000, "required": True},
        ],
    ),
    "macd": StrategyTemplate(
        type="macd",
        name="MACD策略",
        description="基于MACD金叉死叉信号交易，适合趋势行情",
        default_params={
            "fastPeriod": 12,
            "slowPeriod": 26,
            "signalPeriod": 9,
            "positionSize": 0.1,
        },
        param_schema=[
            {"key": "fastPeriod", "label": "快线周期", "type": "number", "default": 12, "required": True},
            {"key": "slowPeriod", "label": "慢线周期", "type": "number", "default": 26, "required": True},
            {"key": "signalPeriod", "label": "信号线周期", "type": "number", "default": 9, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
    "bollinger": StrategyTemplate(
        type="bollinger",
        name="布林带策略",
        description="基于布林带上下轨突破信号交易，适合波动行情",
        default_params={
            "period": 20,
            "stdDev": 2,
            "positionSize": 0.1,
        },
        param_schema=[
            {"key": "period", "label": "周期", "type": "number", "default": 20, "required": True},
            {"key": "stdDev", "label": "标准差倍数", "type": "number", "default": 2, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
    "rsi": StrategyTemplate(
        type="rsi",
        name="RSI策略",
        description="基于RSI超买超卖信号交易，适合震荡行情",
        default_params={
            "period": 14,
            "overbought": 70,
            "oversold": 30,
            "positionSize": 0.1,
        },
        param_schema=[
            {"key": "period", "label": "RSI周期", "type": "number", "default": 14, "required": True},
            {"key": "overbought", "label": "超买线", "type": "number", "default": 70, "required": True},
            {"key": "oversold", "label": "超卖线", "type": "number", "default": 30, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
    "ma_cross": StrategyTemplate(
        type="ma_cross",
        name="均线交叉策略",
        description="基于快慢均线交叉信号交易，适合趋势行情",
        default_params={
            "fastPeriod": 5,
            "slowPeriod": 20,
            "positionSize": 0.1,
        },
        param_schema=[
            {"key": "fastPeriod", "label": "快线周期", "type": "number", "default": 5, "required": True},
            {"key": "slowPeriod", "label": "慢线周期", "type": "number", "default": 20, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
    "trend_pullback_vwap_atr": StrategyTemplate(
        type="trend_pullback_vwap_atr",
        name="趋势回踩 VWAP ATR 策略",
        description="在上升趋势中回踩均线/VWAP支撑后入场，ATR动态止损止盈，适合趋势行情",
        default_params={
            "emaFast": 20,
            "emaMid": 50,
            "emaSlow": 200,
            "vwapPeriod": 20,
            "atrPeriod": 14,
            "rsiPeriod": 14,
            "volumeMaPeriod": 20,
            "atrStopMultiplier": 1.5,
            "atrTakeMultiplier": 2.0,
            "minRiskReward": 1.5,
            "rsiThreshold": 50,
            "positionSize": 0.1,
        },
        param_schema=[
            {"key": "emaFast", "label": "快速EMA周期", "type": "number", "default": 20, "required": True},
            {"key": "emaMid", "label": "中期EMA周期", "type": "number", "default": 50, "required": True},
            {"key": "emaSlow", "label": "慢速EMA周期", "type": "number", "default": 200, "required": True},
            {"key": "vwapPeriod", "label": "VWAP周期", "type": "number", "default": 20, "required": True},
            {"key": "atrPeriod", "label": "ATR周期", "type": "number", "default": 14, "required": True},
            {"key": "rsiPeriod", "label": "RSI周期", "type": "number", "default": 14, "required": True},
            {"key": "volumeMaPeriod", "label": "成交量均线周期", "type": "number", "default": 20, "required": True},
            {"key": "atrStopMultiplier", "label": "止损ATR倍数", "type": "number", "default": 1.5, "required": True},
            {"key": "atrTakeMultiplier", "label": "止盈ATR倍数", "type": "number", "default": 2.0, "required": True},
            {"key": "minRiskReward", "label": "最小盈亏比", "type": "number", "default": 1.5, "required": True},
            {"key": "rsiThreshold", "label": "RSI阈值", "type": "number", "default": 50, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
}


def get_template(strategy_type: str) -> StrategyTemplate | None:
    """Look up a strategy template by type key."""
    return TEMPLATES.get(strategy_type)


def get_all_templates() -> list[StrategyTemplate]:
    """Return all built-in templates."""
    return list(TEMPLATES.values())
