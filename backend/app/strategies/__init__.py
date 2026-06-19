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
from app.strategies.bollinger_strategy import BollingerBreakoutStrategy
from app.strategies.ma_cross_strategy import MACrossStrategy
from app.strategies.grid_strategy import GridTradingStrategy

__all__ = [
    "StrategyTemplate", "TEMPLATES", "StrategyType",
    "TrendPullbackVwapAtrStrategy", "BollingerBreakoutStrategy",
    "MACrossStrategy", "GridStrategy", "StrategySignal",
]

from typing import Any, Literal


# Supported strategy type keys
StrategyType = Literal[
    "grid", "macd", "bollinger", "rsi", "ma_cross",
    "trend_pullback_vwap_atr", "martingale", "dca", "arbitrage",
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
            "gridType": "arithmetic",
        },
        param_schema=[
            {"key": "gridCount", "label": "网格数量", "type": "number", "default": 10, "required": True},
            {"key": "upperPrice", "label": "上限价格", "type": "number", "default": 0, "required": True},
            {"key": "lowerPrice", "label": "下限价格", "type": "number", "default": 0, "required": True},
            {"key": "totalInvestment", "label": "总投资额", "type": "number", "default": 1000, "required": True},
            {"key": "gridType", "label": "网格类型", "type": "select", "default": "arithmetic", "required": True, "options": ["arithmetic", "geometric"]},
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
        name="布林带突破策略",
        description="基于布林带上下轨突破信号交易，放量确认，适合波动行情",
        default_params={
            "bollPeriod": 20,
            "bollStdDev": 2.0,
            "rsiPeriod": 14,
            "volumeMaPeriod": 20,
            "rsiOverbought": 70,
            "rsiOversold": 30,
            "atrStopMultiplier": 1.5,
            "atrTakeMultiplier": 2.0,
            "minRiskReward": 1.5,
            "positionSize": 0.1,
        },
        param_schema=[
            {"key": "bollPeriod", "label": "布林带周期", "type": "number", "default": 20, "required": True},
            {"key": "bollStdDev", "label": "标准差倍数", "type": "number", "default": 2.0, "required": True},
            {"key": "rsiPeriod", "label": "RSI周期", "type": "number", "default": 14, "required": True},
            {"key": "volumeMaPeriod", "label": "成交量均线周期", "type": "number", "default": 20, "required": True},
            {"key": "rsiOverbought", "label": "RSI超买线", "type": "number", "default": 70, "required": True},
            {"key": "rsiOversold", "label": "RSI超卖线", "type": "number", "default": 30, "required": True},
            {"key": "atrStopMultiplier", "label": "止损ATR倍数", "type": "number", "default": 1.5, "required": True},
            {"key": "atrTakeMultiplier", "label": "止盈ATR倍数", "type": "number", "default": 2.0, "required": True},
            {"key": "minRiskReward", "label": "最小盈亏比", "type": "number", "default": 1.5, "required": True},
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
        description="基于快慢均线金叉死叉信号交易，支持趋势线过滤，适合趋势行情",
        default_params={
            "fastPeriod": 10,
            "slowPeriod": 30,
            "trendPeriod": 60,
            "maType": "ema",
            "atrStopMultiplier": 1.5,
            "atrTakeMultiplier": 2.0,
            "minRiskReward": 1.5,
            "positionSize": 0.1,
            "rsiPeriod": 14,
            "rsiFilter": True,
        },
        param_schema=[
            {"key": "fastPeriod", "label": "快线周期", "type": "number", "default": 10, "required": True},
            {"key": "slowPeriod", "label": "慢线周期", "type": "number", "default": 30, "required": True},
            {"key": "trendPeriod", "label": "趋势线周期(0=禁用)", "type": "number", "default": 60, "required": True},
            {"key": "maType", "label": "均线类型", "type": "select", "default": "ema", "required": True, "options": ["ema", "sma"]},
            {"key": "atrStopMultiplier", "label": "止损ATR倍数", "type": "number", "default": 1.5, "required": True},
            {"key": "atrTakeMultiplier", "label": "止盈ATR倍数", "type": "number", "default": 2.0, "required": True},
            {"key": "minRiskReward", "label": "最小盈亏比", "type": "number", "default": 1.5, "required": True},
            {"key": "positionSize", "label": "仓位比例", "type": "number", "default": 0.1, "required": True},
            {"key": "rsiPeriod", "label": "RSI周期", "type": "number", "default": 14, "required": True},
            {"key": "rsiFilter", "label": "RSI过滤", "type": "boolean", "default": True, "required": False},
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
    "martingale": StrategyTemplate(
        type="martingale",
        name="马丁格尔策略",
        description="亏损加仓策略，每次亏损后加倍投入，回本即止盈，风险极高",
        default_params={
            "baseAmount": 100,
            "multiplier": 2.0,
            "maxLevels": 5,
            "takeProfitPct": 1.0,
            "stopLossPct": 10.0,
        },
        param_schema=[
            {"key": "baseAmount", "label": "基础金额", "type": "number", "default": 100, "required": True},
            {"key": "multiplier", "label": "加仓倍数", "type": "number", "default": 2.0, "required": True},
            {"key": "maxLevels", "label": "最大加仓层数", "type": "number", "default": 5, "required": True},
            {"key": "takeProfitPct", "label": "止盈百分比", "type": "number", "default": 1.0, "required": True},
            {"key": "stopLossPct", "label": "止损百分比", "type": "number", "default": 10.0, "required": True},
        ],
    ),
    "dca": StrategyTemplate(
        type="dca",
        name="定投策略",
        description="定期定额投资，支持智能定投（估值低时多投），适合长线积累",
        default_params={
            "investAmount": 100,
            "interval": "daily",
            "smartDCA": False,
            "lowThreshold": 0.2,
            "highMultiple": 1.5,
        },
        param_schema=[
            {"key": "investAmount", "label": "每次投资金额", "type": "number", "default": 100, "required": True},
            {"key": "interval", "label": "投资间隔", "type": "select", "default": "daily", "required": True, "options": ["daily", "weekly", "monthly"]},
            {"key": "smartDCA", "label": "智能定投", "type": "boolean", "default": False, "required": False},
            {"key": "lowThreshold", "label": "低估阈值(%)", "type": "number", "default": 0.2, "required": False},
            {"key": "highMultiple", "label": "低估时倍数", "type": "number", "default": 1.5, "required": False},
        ],
    ),
    "arbitrage": StrategyTemplate(
        type="arbitrage",
        name="套利策略",
        description="期现套利/跨交易所价差套利基础框架",
        default_params={
            "arbitrageType": "spot_futures",
            "minSpreadPct": 0.3,
            "takeProfitPct": 0.1,
            "maxPosition": 5000,
            "hedgeRatio": 1.0,
        },
        param_schema=[
            {"key": "arbitrageType", "label": "套利类型", "type": "select", "default": "spot_futures", "required": True, "options": ["spot_futures", "cross_exchange"]},
            {"key": "minSpreadPct", "label": "最小价差(%)", "type": "number", "default": 0.3, "required": True},
            {"key": "takeProfitPct", "label": "止盈(%)", "type": "number", "default": 0.1, "required": True},
            {"key": "maxPosition", "label": "最大持仓金额", "type": "number", "default": 5000, "required": True},
            {"key": "hedgeRatio", "label": "对冲比例", "type": "number", "default": 1.0, "required": True},
        ],
    ),
}


def get_template(strategy_type: str) -> StrategyTemplate | None:
    """Look up a strategy template by type key."""
    return TEMPLATES.get(strategy_type)


def get_all_templates() -> list[StrategyTemplate]:
    """Return all built-in templates."""
    return list(TEMPLATES.values())
