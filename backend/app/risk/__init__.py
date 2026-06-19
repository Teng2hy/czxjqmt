"""5-layer risk evaluation engine — complete implementation.

Layers (evaluated in order):
  1. Account-level   — max daily loss, max drawdown, max positions, max strategies
  2. Exchange-level  — max capital ratio, max daily loss, max positions, order frequency
  3. Strategy-level  — max capital ratio, max loss, max drawdown, daily trade limit, consecutive losses
  4. Symbol-level    — max position ratio, max order amount, max slippage, blacklist, pause
  5. Order-level     — balance check, position limit, leverage limit, stop-loss, slippage, duplicate, stale quote, frequency, min size, max leverage

Each rule can produce: approve / warn / reject.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.risk import RiskRule, RiskEvent
from ..models.order import OrderIntent, Order
from ..models.position import Position

logger = logging.getLogger(__name__)


class RiskAction(str, Enum):
    APPROVE = "approve"
    WARN = "warn"
    REJECT = "reject"


class RiskResult:
    """Outcome of evaluating an order intent through all risk layers."""

    __slots__ = ("action", "reasons", "layer_results")

    def __init__(self, action: RiskAction = RiskAction.APPROVE, reasons: list[str] | None = None):
        self.action = action
        self.reasons: list[str] = reasons or []
        self.layer_results: dict[str, list[str]] = {}

    @property
    def approved(self) -> bool:
        return self.action != RiskAction.REJECT

    def add_reason(self, reason: str) -> None:
        self.reasons.append(reason)

    def add_layer_result(self, layer: str, message: str) -> None:
        self.layer_results.setdefault(layer, []).append(message)


# ---------------------------------------------------------------------------
# Default risk rules (inserted on first startup)
# ---------------------------------------------------------------------------

DEFAULT_RULES: list[dict[str, Any]] = [
    # Account-level
    {"level": "account", "rule_type": "max_daily_loss_pct", "threshold": 2.0, "action": "reject"},
    {"level": "account", "rule_type": "max_drawdown_pct", "threshold": 5.0, "action": "reject"},
    {"level": "account", "rule_type": "max_open_positions", "threshold": 3, "action": "reject"},
    {"level": "account", "rule_type": "max_active_strategies", "threshold": 3, "action": "reject"},
    {"level": "account", "rule_type": "allow_futures", "threshold": 0, "action": "reject"},
    {"level": "account", "rule_type": "allow_short", "threshold": 0, "action": "reject"},
    {"level": "account", "rule_type": "allow_live_trading", "threshold": 0, "action": "reject"},
    # Exchange-level
    {"level": "exchange", "rule_type": "max_capital_ratio", "threshold": 0.5, "action": "reject"},
    {"level": "exchange", "rule_type": "max_daily_loss", "threshold": 5000, "action": "reject"},
    {"level": "exchange", "rule_type": "max_positions", "threshold": 10, "action": "reject"},
    {"level": "exchange", "rule_type": "max_order_frequency", "threshold": 30, "action": "reject"},
    # Strategy-level
    {"level": "strategy", "rule_type": "max_capital_ratio", "threshold": 0.3, "action": "reject"},
    {"level": "strategy", "rule_type": "max_loss_pct", "threshold": 5.0, "action": "reject"},
    {"level": "strategy", "rule_type": "max_drawdown_pct", "threshold": 10.0, "action": "reject"},
    {"level": "strategy", "rule_type": "max_daily_trades", "threshold": 20, "action": "reject"},
    {"level": "strategy", "rule_type": "consecutive_loss_pause", "threshold": 3, "action": "reject"},
    {"level": "strategy", "rule_type": "allow_martingale", "threshold": 0, "action": "reject"},
    {"level": "strategy", "rule_type": "allow_reverse_open", "threshold": 0, "action": "warn"},
    # Symbol-level
    {"level": "symbol", "rule_type": "max_position_ratio", "threshold": 0.25, "action": "reject"},
    {"level": "symbol", "rule_type": "max_order_amount", "threshold": 10000, "action": "reject"},
    {"level": "symbol", "rule_type": "max_slippage_pct", "threshold": 0.3, "action": "reject"},
    {"level": "symbol", "rule_type": "blacklist", "threshold": 0, "action": "reject"},
    {"level": "symbol", "rule_type": "trading_paused", "threshold": 0, "action": "reject"},
    # Order-level
    {"level": "order", "rule_type": "balance_check", "threshold": 0, "action": "reject"},
    {"level": "order", "rule_type": "position_limit", "threshold": 0, "action": "reject"},
    {"level": "order", "rule_type": "leverage_limit", "threshold": 2, "action": "reject"},
    {"level": "order", "rule_type": "stop_loss_required", "threshold": 1, "action": "reject"},
    {"level": "order", "rule_type": "slippage_check", "threshold": 0.3, "action": "reject"},
    {"level": "order", "rule_type": "duplicate_check", "threshold": 5, "action": "warn"},
    {"level": "order", "rule_type": "stale_quote_check", "threshold": 30, "action": "reject"},
    {"level": "order", "rule_type": "order_frequency", "threshold": 10, "action": "reject"},
    {"level": "order", "rule_type": "min_order_size", "threshold": 10, "action": "reject"},
    {"level": "order", "rule_type": "max_leverage", "threshold": 2, "action": "reject"},
    {"level": "order", "rule_type": "realtime_slippage", "threshold": 0.5, "action": "reject"},
    {"level": "order", "rule_type": "volatility_check", "threshold": 5.0, "action": "warn"},
    {"level": "order", "rule_type": "atr_spike_check", "threshold": 3.0, "action": "reject"},
]


async def ensure_default_rules(db: AsyncSession) -> None:
    """Insert default risk rules if none exist."""
    result = await db.execute(select(func.count()).select_from(RiskRule))
    count = result.scalar() or 0
    if count > 0:
        return
    for rule_data in DEFAULT_RULES:
        rule = RiskRule(
            level=rule_data["level"],
            rule_type=rule_data["rule_type"],
            threshold=rule_data["threshold"],
            action=rule_data["action"],
            is_active=True,
        )
        db.add(rule)
    await db.flush()
    logger.info("Inserted %d default risk rules", len(DEFAULT_RULES))


# ---------------------------------------------------------------------------
# Main evaluation entry point
# ---------------------------------------------------------------------------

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
# Layer 1: Account-level checks
# ---------------------------------------------------------------------------

def _check_account_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Account-level risk: daily loss, drawdown, positions, strategies, permissions."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_daily_loss_pct":
            daily_loss_pct = ctx.get("account_daily_loss_pct", 0.0)
            if daily_loss_pct > threshold:
                _apply_rule(rule, result, f"账户日亏损比例 {daily_loss_pct:.2f}% 超过阈值 {threshold:.2f}%")
                result.add_layer_result("account", f"日亏损比例 {daily_loss_pct:.2f}% > {threshold:.2f}%")

        case "max_drawdown_pct":
            drawdown_pct = ctx.get("account_drawdown_pct", 0.0)
            if drawdown_pct > threshold:
                _apply_rule(rule, result, f"账户最大回撤 {drawdown_pct:.2f}% 超过阈值 {threshold:.2f}%")
                result.add_layer_result("account", f"回撤 {drawdown_pct:.2f}% > {threshold:.2f}%")

        case "max_open_positions":
            open_positions = ctx.get("account_open_positions", 0)
            if open_positions >= int(threshold):
                _apply_rule(rule, result, f"账户持仓数 {open_positions} 超过阈值 {int(threshold)}")
                result.add_layer_result("account", f"持仓数 {open_positions} >= {int(threshold)}")

        case "max_active_strategies":
            active_strategies = ctx.get("account_active_strategies", 0)
            if active_strategies >= int(threshold):
                _apply_rule(rule, result, f"账户活跃策略数 {active_strategies} 超过阈值 {int(threshold)}")
                result.add_layer_result("account", f"策略数 {active_strategies} >= {int(threshold)}")

        case "allow_futures":
            is_futures = ctx.get("is_futures", False)
            if is_futures and threshold == 0:
                _apply_rule(rule, result, "账户不允许合约交易")
                result.add_layer_result("account", "合约交易未允许")

        case "allow_short":
            is_short = intent.side == "sell"
            if is_short and threshold == 0:
                _apply_rule(rule, result, "账户不允许做空")
                result.add_layer_result("account", "做空未允许")

        case "allow_live_trading":
            is_live = ctx.get("is_live_trading", False)
            if is_live and threshold == 0:
                _apply_rule(rule, result, "账户未开启实盘交易权限")
                result.add_layer_result("account", "实盘交易未允许")

        case "max_loss":
            # Legacy rule — treat as absolute daily loss
            daily_loss = ctx.get("account_daily_loss", 0.0)
            if daily_loss > threshold:
                _apply_rule(rule, result, f"账户日亏损 {daily_loss} 超过阈值 {threshold}")
                result.add_layer_result("account", f"日亏损 {daily_loss} > {threshold}")

        case "max_daily_trades":
            daily_trades = ctx.get("account_daily_trades", 0)
            if daily_trades >= int(threshold):
                _apply_rule(rule, result, f"账户日交易次数 {daily_trades} 超过阈值 {int(threshold)}")
                result.add_layer_result("account", f"日交易次数 {daily_trades} >= {int(threshold)}")


# ---------------------------------------------------------------------------
# Layer 2: Exchange-level checks
# ---------------------------------------------------------------------------

def _check_exchange_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Exchange-level risk: capital ratio, daily loss, positions, order frequency."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_capital_ratio":
            capital_ratio = ctx.get("exchange_capital_ratio", 0.0)
            if capital_ratio > threshold:
                _apply_rule(rule, result, f"交易所资金占用比例 {capital_ratio:.2%} 超过阈值 {threshold:.2%}")
                result.add_layer_result("exchange", f"资金占用 {capital_ratio:.2%} > {threshold:.2%}")

        case "max_daily_loss":
            exchange_daily_loss = ctx.get("exchange_daily_loss", 0.0)
            if exchange_daily_loss > threshold:
                _apply_rule(rule, result, f"交易所日亏损 {exchange_daily_loss:.2f} 超过阈值 {threshold:.2f}")
                result.add_layer_result("exchange", f"日亏损 {exchange_daily_loss:.2f} > {threshold:.2f}")

        case "max_positions":
            exchange_positions = ctx.get("exchange_open_positions", 0)
            if exchange_positions >= int(threshold):
                _apply_rule(rule, result, f"交易所持仓数 {exchange_positions} 超过阈值 {int(threshold)}")
                result.add_layer_result("exchange", f"持仓数 {exchange_positions} >= {int(threshold)}")

        case "max_order_frequency":
            order_freq = ctx.get("exchange_order_frequency", 0)
            if order_freq >= int(threshold):
                _apply_rule(rule, result, f"交易所下单频率 {order_freq}次/分钟 超过阈值 {int(threshold)}次/分钟")
                result.add_layer_result("exchange", f"下单频率 {order_freq} >= {int(threshold)}")

        case "max_position_ratio":
            # Legacy support
            ratio = ctx.get("exchange_position_ratio", 0.0)
            if ratio > threshold:
                _apply_rule(rule, result, f"交易所持仓比例 {ratio:.2%} 超过阈值 {threshold:.2%}")
                result.add_layer_result("exchange", f"持仓比例 {ratio:.2%} > {threshold:.2%}")


# ---------------------------------------------------------------------------
# Layer 3: Strategy-level checks
# ---------------------------------------------------------------------------

def _check_strategy_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Strategy-level risk: capital, loss, drawdown, trades, consecutive losses, permissions."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_capital_ratio":
            strategy_capital = ctx.get("strategy_capital_ratio", 0.0)
            if strategy_capital > threshold:
                _apply_rule(rule, result, f"策略资金占用比例 {strategy_capital:.2%} 超过阈值 {threshold:.2%}")
                result.add_layer_result("strategy", f"资金占用 {strategy_capital:.2%} > {threshold:.2%}")

        case "max_loss_pct":
            strategy_loss_pct = ctx.get("strategy_loss_pct", 0.0)
            if strategy_loss_pct > threshold:
                _apply_rule(rule, result, f"策略亏损比例 {strategy_loss_pct:.2f}% 超过阈值 {threshold:.2f}%")
                result.add_layer_result("strategy", f"亏损 {strategy_loss_pct:.2f}% > {threshold:.2f}%")

        case "max_drawdown_pct":
            strategy_dd = ctx.get("strategy_drawdown_pct", 0.0)
            if strategy_dd > threshold:
                _apply_rule(rule, result, f"策略最大回撤 {strategy_dd:.2f}% 超过阈值 {threshold:.2f}%")
                result.add_layer_result("strategy", f"回撤 {strategy_dd:.2f}% > {threshold:.2f}%")

        case "max_daily_trades":
            strategy_daily_trades = ctx.get("strategy_daily_trades", 0)
            if strategy_daily_trades >= int(threshold):
                _apply_rule(rule, result, f"策略日交易次数 {strategy_daily_trades} 超过阈值 {int(threshold)}")
                result.add_layer_result("strategy", f"日交易次数 {strategy_daily_trades} >= {int(threshold)}")

        case "consecutive_loss_pause":
            consecutive_losses = ctx.get("strategy_consecutive_losses", 0)
            if consecutive_losses >= int(threshold):
                _apply_rule(rule, result, f"策略连续亏损 {consecutive_losses} 次，暂停交易")
                result.add_layer_result("strategy", f"连续亏损 {consecutive_losses} >= {int(threshold)}")

        case "allow_martingale":
            is_martingale = ctx.get("is_martingale", False)
            if is_martingale and threshold == 0:
                _apply_rule(rule, result, "策略不允许马丁加仓")
                result.add_layer_result("strategy", "马丁加仓未允许")

        case "allow_reverse_open":
            is_reverse = ctx.get("is_reverse_open", False)
            if is_reverse and threshold == 0:
                _apply_rule(rule, result, "策略不允许反向开仓")
                result.add_layer_result("strategy", "反向开仓未允许")

        case "max_open_positions":
            open_positions = ctx.get("strategy_open_positions", 0)
            if open_positions >= int(threshold):
                _apply_rule(rule, result, f"策略持仓数 {open_positions} 超过阈值 {int(threshold)}")
                result.add_layer_result("strategy", f"持仓数 {open_positions} >= {int(threshold)}")


# ---------------------------------------------------------------------------
# Layer 4: Symbol-level checks
# ---------------------------------------------------------------------------

def _check_symbol_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Symbol-level risk: position ratio, order amount, slippage, blacklist, pause."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "max_position_ratio":
            symbol_pos_ratio = ctx.get("symbol_position_ratio", 0.0)
            if symbol_pos_ratio > threshold:
                _apply_rule(rule, result, f"交易对 {intent.symbol} 仓位比例 {symbol_pos_ratio:.2%} 超过阈值 {threshold:.2%}")
                result.add_layer_result("symbol", f"仓位比例 {symbol_pos_ratio:.2%} > {threshold:.2%}")

        case "max_order_amount":
            order_amount = ctx.get("order_amount", 0.0)
            if order_amount > threshold:
                _apply_rule(rule, result, f"交易对 {intent.symbol} 单笔金额 {order_amount:.2f} 超过阈值 {threshold:.2f}")
                result.add_layer_result("symbol", f"金额 {order_amount:.2f} > {threshold:.2f}")

        case "max_slippage_pct":
            slippage_pct = ctx.get("slippage_pct", 0.0)
            if slippage_pct > threshold:
                _apply_rule(rule, result, f"交易对 {intent.symbol} 滑点 {slippage_pct:.2f}% 超过阈值 {threshold:.2f}%")
                result.add_layer_result("symbol", f"滑点 {slippage_pct:.2f}% > {threshold:.2f}%")

        case "blacklist":
            is_blacklisted = ctx.get("symbol_blacklisted", False)
            if is_blacklisted:
                _apply_rule(rule, result, f"交易对 {intent.symbol} 在黑名单中")
                result.add_layer_result("symbol", f"{intent.symbol} 在黑名单")

        case "trading_paused":
            is_paused = ctx.get("symbol_trading_paused", False)
            if is_paused:
                _apply_rule(rule, result, f"交易对 {intent.symbol} 交易已暂停")
                result.add_layer_result("symbol", f"{intent.symbol} 交易暂停")

        case "max_position_size":
            # Legacy support
            current_size = ctx.get("symbol_position_size", 0.0)
            if current_size + float(intent.quantity) > threshold:
                _apply_rule(rule, result, f"交易对 {intent.symbol} 持仓将超过阈值 {threshold}")
                result.add_layer_result("symbol", f"持仓超限")


# ---------------------------------------------------------------------------
# Layer 5: Order-level checks
# ---------------------------------------------------------------------------

def _check_order_layer(
    rule: RiskRule, intent: OrderIntent, ctx: dict[str, Any], result: RiskResult
) -> None:
    """Order-level risk: balance, position, leverage, stop-loss, slippage, duplicate, stale, frequency, size."""
    threshold = float(rule.threshold)
    match rule.rule_type:
        case "balance_check":
            available_balance = ctx.get("available_balance", 0.0)
            order_value = ctx.get("order_amount", float(intent.quantity) * (float(intent.price) if intent.price else 0))
            if order_value > available_balance and available_balance > 0:
                _apply_rule(rule, result, f"余额不足: 需要 {order_value:.2f}, 可用 {available_balance:.2f}")
                result.add_layer_result("order", f"余额不足 {available_balance:.2f}")

        case "position_limit":
            current_position = ctx.get("symbol_position_size", 0.0)
            max_position = ctx.get("max_symbol_position", float("inf"))
            if current_position + float(intent.quantity) > max_position:
                _apply_rule(rule, result, f"仓位超限: 当前 {current_position} + {intent.quantity} > {max_position}")
                result.add_layer_result("order", "仓位超限")

        case "leverage_limit":
            leverage = ctx.get("leverage", 1)
            if leverage > int(threshold):
                _apply_rule(rule, result, f"杠杆超限: {leverage}x > {int(threshold)}x")
                result.add_layer_result("order", f"杠杆 {leverage}x > {int(threshold)}x")

        case "stop_loss_required":
            has_stop_loss = ctx.get("has_stop_loss", False)
            if not has_stop_loss and threshold >= 1:
                _apply_rule(rule, result, "未设置止损")
                result.add_layer_result("order", "缺少止损")

        case "slippage_check":
            slippage_pct = ctx.get("slippage_pct", 0.0)
            if slippage_pct > threshold:
                _apply_rule(rule, result, f"滑点过大: {slippage_pct:.2f}% > {threshold:.2f}%")
                result.add_layer_result("order", f"滑点 {slippage_pct:.2f}% > {threshold:.2f}%")

        case "duplicate_check":
            recent_same_orders = ctx.get("recent_same_orders", 0)
            if recent_same_orders >= int(threshold):
                _apply_rule(rule, result, f"重复下单: 最近相似订单 {recent_same_orders} 次")
                result.add_layer_result("order", f"重复下单 {recent_same_orders} 次")

        case "stale_quote_check":
            quote_age_seconds = ctx.get("quote_age_seconds", 0)
            if quote_age_seconds > threshold:
                _apply_rule(rule, result, f"行情过期: 行情延迟 {quote_age_seconds}s > {threshold:.0f}s")
                result.add_layer_result("order", f"行情过期 {quote_age_seconds}s")

        case "order_frequency":
            recent_orders = ctx.get("recent_order_count", 0)
            if recent_orders >= int(threshold):
                _apply_rule(rule, result, f"下单频率过高: 最近 {recent_orders} 次")
                result.add_layer_result("order", f"频率 {recent_orders} >= {int(threshold)}")

        case "min_order_size":
            order_value = ctx.get("order_amount", 0.0)
            if order_value < threshold:
                _apply_rule(rule, result, f"订单金额 {order_value:.2f} 低于最小阈值 {threshold:.2f}")
                result.add_layer_result("order", f"金额 {order_value:.2f} < {threshold:.2f}")

        case "max_leverage":
            leverage = ctx.get("leverage", 1)
            if leverage > int(threshold):
                _apply_rule(rule, result, f"杠杆超限: {leverage}x > 最大 {int(threshold)}x")
                result.add_layer_result("order", f"杠杆 {leverage}x > {int(threshold)}x")

        case "max_order_size":
            if float(intent.quantity) > threshold:
                _apply_rule(rule, result, f"单笔订单数量 {intent.quantity} 超过阈值 {threshold}")
                result.add_layer_result("order", f"数量超限")

        case "min_order_size_qty":
            if float(intent.quantity) < threshold:
                _apply_rule(rule, result, f"单笔订单数量 {intent.quantity} 低于最小阈值 {threshold}")
                result.add_layer_result("order", f"数量不足")

        case "price_deviation":
            deviation = ctx.get("price_deviation_pct", 0.0)
            if deviation > threshold:
                _apply_rule(rule, result, f"价格偏差 {deviation:.2%} 超过阈值 {threshold:.2%}")
                result.add_layer_result("order", f"价格偏差 {deviation:.2%}")

        case "realtime_slippage":
            expected_price = ctx.get("expected_price", 0.0)
            actual_price = ctx.get("actual_price", 0.0)
            if expected_price > 0 and actual_price > 0:
                slip = abs(actual_price - expected_price) / expected_price * 100
                if slip > threshold:
                    _apply_rule(rule, result, f"实时滑点 {slip:.3f}% 超过阈值 {threshold:.3f}%")
                    result.add_layer_result("order", f"实时滑点 {slip:.3f}% > {threshold:.3f}%")

        case "volatility_check":
            atr_pct = ctx.get("atr_pct", 0.0)
            atr_spike_ratio = ctx.get("atr_spike_ratio", 1.0)
            if atr_pct > threshold:
                _apply_rule(rule, result, f"波动率过高 ATR%={atr_pct:.2f}% > {threshold:.2f}%")
                result.add_layer_result("order", f"ATR波动 {atr_pct:.2f}% > {threshold:.2f}%")
            elif atr_spike_ratio > 3.0:
                _apply_rule(rule, result, f"ATR突变 当前是均值{atr_spike_ratio:.1f}倍")
                result.add_layer_result("order", f"ATR突变 {atr_spike_ratio:.1f}x")

        case "atr_spike_check":
            atr_spike_ratio = ctx.get("atr_spike_ratio", 1.0)
            if atr_spike_ratio > threshold:
                _apply_rule(rule, result, f"ATR突变倍数 {atr_spike_ratio:.1f}x 超过阈值 {threshold:.1f}x")
                result.add_layer_result("order", f"ATR突变 {atr_spike_ratio:.1f}x")


# ---------------------------------------------------------------------------
# Rule application helper
# ---------------------------------------------------------------------------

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
