"""5-layer risk evaluation engine.

Layers (evaluated in order):
  1. Account-level   — max loss, max daily trades
  2. Exchange-level  — exchange-specific limits
  3. Strategy-level  — max open positions per strategy
  4. Symbol-level    — position limits per trading pair
  5. Order-level     — single order size, price sanity

Each rule can produce: approve / warn / reject.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.risk import RiskRule, RiskEvent
from ..models.order import OrderIntent


class RiskAction(str, Enum):
    APPROVE = "approve"
    WARN = "warn"
    REJECT = "reject"


class RiskResult:
    """Outcome of evaluating an order intent through all risk layers."""

    __slots__ = ("action", "reasons")

    def __init__(self, action: RiskAction = RiskAction.APPROVE, reasons: list[str] | None = None):
        self.action = action
        self.reasons: list[str] = reasons or []

    @property
    def approved(self) -> bool:
        return self.action != RiskAction.REJECT

    def add_reason(self, reason: str) -> None:
        self.reasons.append(reason)


async def evaluate_risk(
    db: AsyncSession,
    intent: OrderIntent,
    context: dict[str, Any] | None = None,
) -> RiskResult:
    """Evaluate an OrderIntent through all 5 risk layers.

    Returns a RiskResult indicating whether the intent should proceed.
    """
    result = RiskResult()
    ctx = context or {}

    # Fetch all active risk rules
    stmt = select(RiskRule).where(RiskRule.is_active.is_(True))
    rules = (await db.execute(stmt)).scalars().all()

    for rule in rules:
        match rule.level:
            case "account":
                _check_account_layer(rule, intent, ctx, result)
            case "exchange":
                _check_exchange_layer(rule, intent, ctx, result)
            case "strategy":
                _check_strategy_layer(rule, intent, ctx, result)
            case "symbol":
                _check_symbol_layer(rule, intent, ctx, result)
            case "order":
                _check_order_layer(rule, intent, ctx, result)

    # If any rule rejected, mark the intent
    if result.action == RiskAction.REJECT:
        intent.risk_status = "rejected"
        intent.risk_reason = "; ".join(result.reasons)
    elif result.action == RiskAction.WARN:
        intent.risk_status = "approved"
        intent.risk_reason = "WARN: " + "; ".join(result.reasons)
    else:
        intent.risk_status = "approved"

    # Record risk events for warnings and rejections
    if result.action in (RiskAction.WARN, RiskAction.REJECT):
        event = RiskEvent(
            rule_id=None,
            intent_id=intent.id,
            level="order",
            severity="warning" if result.action == RiskAction.WARN else "critical",
            message="; ".join(result.reasons),
        )
        db.add(event)

    return result


# ---------------------------------------------------------------------------
# Layer-specific checks
# ---------------------------------------------------------------------------

def _check_account_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Account-level risk: max daily loss, max daily trade count."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_loss":
            daily_loss = ctx.get("account_daily_loss", 0.0)
            if daily_loss > threshold:
                _apply_rule(rule, result, f"账户日亏损 {daily_loss} 超过阈值 {threshold}")
        case "max_daily_trades":
            daily_trades = ctx.get("account_daily_trades", 0)
            if daily_trades >= int(threshold):
                _apply_rule(rule, result, f"账户日交易次数 {daily_trades} 超过阈值 {int(threshold)}")


def _check_exchange_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Exchange-level risk: exchange-specific limits."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_position_ratio":
            ratio = ctx.get("exchange_position_ratio", 0.0)
            if ratio > threshold:
                _apply_rule(rule, result, f"交易所持仓比例 {ratio:.2%} 超过阈值 {threshold:.2%}")


def _check_strategy_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Strategy-level risk: max open positions per strategy."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_open_positions":
            open_positions = ctx.get("strategy_open_positions", 0)
            if open_positions >= int(threshold):
                _apply_rule(rule, result, f"策略持仓数 {open_positions} 超过阈值 {int(threshold)}")


def _check_symbol_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Symbol-level risk: position limits per trading pair."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_position_size":
            current_size = ctx.get("symbol_position_size", 0.0)
            if current_size + float(intent.quantity) > threshold:
                _apply_rule(rule, result, f"交易对 {intent.symbol} 持仓将超过阈值 {threshold}")


def _check_order_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Order-level risk: single order size, price sanity."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_order_size":
            if float(intent.quantity) > threshold:
                _apply_rule(rule, result, f"单笔订单数量 {intent.quantity} 超过阈值 {threshold}")
        case "min_order_size":
            if float(intent.quantity) < threshold:
                _apply_rule(rule, result, f"单笔订单数量 {intent.quantity} 低于最小阈值 {threshold}")
        case "price_deviation":
            deviation = ctx.get("price_deviation_pct", 0.0)
            if deviation > threshold:
                _apply_rule(rule, result, f"价格偏差 {deviation:.2%} 超过阈值 {threshold:.2%}")


def _apply_rule(rule: RiskRule, result: RiskResult, message: str) -> None:
    """Apply a risk rule's action to the result."""
    match rule.action:
        case "reject":
            result.action = RiskAction.REJECT
            result.add_reason(message)
        case "warn":
            if result.action == RiskAction.APPROVE:
                result.action = RiskAction.WARN
            result.add_reason(message)
        case "throttle":
            result.add_reason(f"[限流] {message}")
