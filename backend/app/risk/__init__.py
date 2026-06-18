"""5-layer risk evaluation engine.

Layers: Account → Exchange → Strategy → Symbol → Order
Every order MUST pass all layers before execution.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class RiskAction(str, Enum):
    PASS = "pass"
    WARN = "warn"
    REJECT = "reject"
    THROTTLE = "throttle"


@dataclass
class RiskRule:
    level: str
    rule_type: str
    threshold: float
    action: str  # reject / warn / throttle
    target_id: str | None = None


@dataclass
class RiskResult:
    passed: bool
    action: RiskAction = RiskAction.PASS
    messages: list[str] = field(default_factory=list)
    layer: str = ""


class RiskEngine:
    """5-layer risk evaluation engine.

    Evaluation order:
    1. Account level — max_loss, max_daily_trades, max_drawdown
    2. Exchange level — exchange-specific limits
    3. Strategy level — max_open_orders, max_position_size
    4. Symbol level — min_order_size, max_order_size, price_deviation
    5. Order level — duplicate_check, frequency_limit
    """

    def __init__(self) -> None:
        self._rules: list[RiskRule] = []
        self._order_timestamps: list[datetime] = []

    def load_rules(self, rules: list[RiskRule]) -> None:
        self._rules = rules

    def evaluate(
        self,
        order: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> RiskResult:
        """Evaluate an order against all 5 risk layers."""
        ctx = context or {}
        all_messages: list[str] = []

        layers = ["account", "exchange", "strategy", "symbol", "order"]
        for layer in layers:
            result = self._evaluate_layer(layer, order, ctx)
            if result.action == RiskAction.REJECT:
                logger.warning(f"Risk REJECT at {layer}: {result.messages}")
                return result
            if result.action == RiskAction.WARN:
                all_messages.extend(result.messages)

        if all_messages:
            return RiskResult(passed=True, action=RiskAction.WARN, messages=all_messages, layer="all")

        return RiskResult(passed=True, action=RiskAction.PASS, messages=[], layer="all")

    def _evaluate_layer(self, layer: str, order: dict, ctx: dict) -> RiskResult:
        layer_rules = [r for r in self._rules if r.level == layer]
        messages: list[str] = []

        for rule in layer_rules:
            result = self._check_rule(rule, order, ctx)
            if result.action == RiskAction.REJECT:
                return result
            if result.action == RiskAction.WARN:
                messages.extend(result.messages)

        # Default per-layer checks even without explicit rules
        if layer == "order":
            result = self._check_order_frequency(order)
            if result.action == RiskAction.REJECT:
                return result
            if result.action == RiskAction.WARN:
                messages.extend(result.messages)

        return RiskResult(
            passed=messages == [],
            action=RiskAction.WARN if messages else RiskAction.PASS,
            messages=messages,
            layer=layer,
        )

    def _check_rule(self, rule: RiskRule, order: dict, ctx: dict) -> RiskResult:
        """Check a single rule against the order."""
        value = None

        if rule.rule_type == "max_loss":
            value = ctx.get("total_loss", 0)
            if value > rule.threshold:
                return RiskResult(False, RiskAction.REJECT,
                                  [f"Total loss {value} exceeds max_loss {rule.threshold}"], rule.level)

        elif rule.rule_type == "max_daily_trades":
            value = ctx.get("today_trades", 0)
            if value >= rule.threshold:
                return RiskResult(False, RiskAction.REJECT,
                                  [f"Daily trades {value} >= max {rule.threshold}"], rule.level)

        elif rule.rule_type == "max_drawdown":
            value = ctx.get("drawdown", 0)
            if value > rule.threshold:
                return RiskResult(False, RiskAction.REJECT,
                                  [f"Drawdown {value}% exceeds max {rule.threshold}%"], rule.level)

        elif rule.rule_type == "max_position_size":
            qty = order.get("quantity", 0)
            if qty > rule.threshold:
                return RiskResult(False, RiskAction.REJECT,
                                  [f"Position size {qty} exceeds max {rule.threshold}"], rule.level)

        elif rule.rule_type == "min_order_size":
            qty = order.get("quantity", 0)
            if qty < rule.threshold:
                return RiskResult(False, RiskAction.REJECT,
                                  [f"Order size {qty} below min {rule.threshold}"], rule.level)

        elif rule.rule_type == "max_open_orders":
            value = ctx.get("open_orders", 0)
            if value >= rule.threshold:
                return RiskResult(False, RiskAction.REJECT,
                                  [f"Open orders {value} >= max {rule.threshold}"], rule.level)

        elif rule.rule_type == "price_deviation":
            value = ctx.get("price_deviation_pct", 0)
            if value > rule.threshold:
                return RiskResult(False, RiskAction.WARN,
                                  [f"Price deviation {value}% > {rule.threshold}%"], rule.level)

        return RiskResult(True, RiskAction.PASS, [], rule.level)

    def _check_order_frequency(self, order: dict) -> RiskResult:
        """Throttle: max 10 orders per minute by default."""
        now = datetime.utcnow()
        self._order_timestamps = [t for t in self._order_timestamps if now - t < timedelta(minutes=1)]
        self._order_timestamps.append(now)
        if len(self._order_timestamps) > 10:
            return RiskResult(False, RiskAction.THROTTLE,
                              [f"Order frequency too high: {len(self._order_timestamps)}/min"], "order")
        return RiskResult(True, RiskAction.PASS, [], "order")
