"""Parameterized strategy templates."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParamDef:
    key: str
    label: str
    type: str  # number / string / boolean
    default: Any = None
    required: bool = True
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None


@dataclass
class StrategyTemplate:
    type: str
    name: str
    description: str
    default_params: dict[str, Any]
    param_schema: list[dict[str, Any]]


TEMPLATES: list[StrategyTemplate] = [
    StrategyTemplate(
        type="grid",
        name="网格策略",
        description="在价格区间内按网格自动低买高卖，适合震荡行情",
        default_params={"gridCount": 10, "upperPrice": 0, "lowerPrice": 0, "totalInvestment": 1000},
        param_schema=[
            {"key": "gridCount", "label": "网格数量", "type": "number", "default": 10, "required": True},
            {"key": "upperPrice", "label": "上限价格", "type": "number", "default": 0, "required": True},
            {"key": "lowerPrice", "label": "下限价格", "type": "number", "default": 0, "required": True},
            {"key": "totalInvestment", "label": "总投资额", "type": "number", "default": 1000, "required": True},
        ],
    ),
    StrategyTemplate(
        type="macd",
        name="MACD策略",
        description="基于MACD金叉死叉信号交易，适合趋势行情",
        default_params={"fastPeriod": 12, "slowPeriod": 26, "signalPeriod": 9, "positionSize": 0.1},
        param_schema=[
            {"key": "fastPeriod", "label": "快线周期", "type": "number", "default": 12, "required": True},
            {"key": "slowPeriod", "label": "慢线周期", "type": "number", "default": 26, "required": True},
            {"key": "signalPeriod", "label": "信号线周期", "type": "number", "default": 9, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
    StrategyTemplate(
        type="bollinger",
        name="布林带策略",
        description="基于布林带突破与回归信号交易，适合波动率变化行情",
        default_params={"period": 20, "stdDev": 2, "positionSize": 0.1},
        param_schema=[
            {"key": "period", "label": "周期", "type": "number", "default": 20, "required": True},
            {"key": "stdDev", "label": "标准差倍数", "type": "number", "default": 2, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
    StrategyTemplate(
        type="rsi",
        name="RSI策略",
        description="基于RSI超买超卖信号交易，适合均值回归行情",
        default_params={"period": 14, "oversold": 30, "overbought": 70, "positionSize": 0.1},
        param_schema=[
            {"key": "period", "label": "RSI周期", "type": "number", "default": 14, "required": True},
            {"key": "oversold", "label": "超卖阈值", "type": "number", "default": 30, "required": True},
            {"key": "overbought", "label": "超买阈值", "type": "number", "default": 70, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
    StrategyTemplate(
        type="ma_cross",
        name="均线交叉策略",
        description="基于快慢均线交叉信号交易，适合趋势行情",
        default_params={"fastPeriod": 5, "slowPeriod": 20, "positionSize": 0.1},
        param_schema=[
            {"key": "fastPeriod", "label": "快线周期", "type": "number", "default": 5, "required": True},
            {"key": "slowPeriod", "label": "慢线周期", "type": "number", "default": 20, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
        ],
    ),
]


def get_template(strategy_type: str) -> StrategyTemplate | None:
    for t in TEMPLATES:
        if t.type == strategy_type:
            return t
    return None


def get_default_params(strategy_type: str) -> dict[str, Any]:
    tmpl = get_template(strategy_type)
    return tmpl.default_params if tmpl else {}
