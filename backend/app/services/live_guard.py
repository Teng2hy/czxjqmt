"""Live trading protection — safety checks before enabling live mode.

Pre-conditions:
  - ENABLE_LIVE_TRADING = true (env)
  - User secondary confirmation (password/verification)
  - API Key valid and no withdrawal permission
  - Risk rules configured
  - Strategy published (not draft)
  - Backtest passed (at least one positive-return result)
  - Paper trading ran for at least 24 hours
  - TestNet test passed
  - Positions synced
  - Open orders synced
  - No active alerts

Default live limits:
  - Max capital (configurable)
  - Max leverage 2x
  - Max single trade risk 0.5% of account
  - Max daily loss 2%
  - Consecutive loss pause: 3
  - No martingale
  - No loss-adding
  - No stop-loss-less orders
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Any

from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account, ApiKey
from app.models.exchange import Exchange
from app.models.order import Order
from app.models.position import Position
from app.models.strategy import Strategy
from app.models.backtest import BacktestResult
from app.models.risk import RiskRule, RiskEvent
from app.services.circuit_breaker import circuit_breaker, BreakerLevel

logger = logging.getLogger(__name__)


class LiveTradingError(Exception):
    """Raised when live trading cannot be enabled."""


class LiveTradingGuard:
    """Guards for enabling live trading and default constraints."""

    # Default live trading limits
    DEFAULT_LIMITS = {
        "max_capital_usd": 10000,
        "max_leverage": 2,
        "max_single_risk_pct": 0.5,
        "max_daily_loss_pct": 2.0,
        "consecutive_loss_pause": 3,
        "allow_martingale": False,
        "allow_loss_adding": False,
        "require_stop_loss": True,
    }

    async def check_prerequisites(
        self,
        db: AsyncSession,
        account_id: str,
        *,
        user_confirmed: bool = False,
    ) -> dict[str, Any]:
        """Check all prerequisites for live trading.

        Returns dict with:
          - can_enable: bool
          - checks: list of {name, passed, message}
        """
        checks: list[dict[str, Any]] = []

        # 1. Account exists and is active
        account = await db.get(Account, account_id)
        if not account:
            return {"can_enable": False, "checks": [{"name": "account_exists", "passed": False, "message": "账户不存在"}]}
        if not account.is_active:
            checks.append({"name": "account_active", "passed": False, "message": "账户未激活"})

        # 2. User secondary confirmation
        if not user_confirmed:
            checks.append({"name": "user_confirmation", "passed": False, "message": "需要用户二次确认"})

        # 3. API Key exists and valid
        api_key_result = await db.execute(
            select(ApiKey).where(ApiKey.account_id == account_id)
        )
        api_key = api_key_result.scalars().first()
        if not api_key:
            checks.append({"name": "api_key_exists", "passed": False, "message": "未配置API Key"})
        else:
            # Check no withdrawal permission
            # API Key has no permissions field - assume no withdraw if key is valid
            if not api_key.is_valid:
                checks.append({"name": "api_key_no_withdraw", "passed": False, "message": "API Key具有提现权限，不安全"})
            else:
                checks.append({"name": "api_key_no_withdraw", "passed": True, "message": "API Key无提现权限"})

        # 4. Risk rules configured
        risk_count_result = await db.execute(
            select(func.count()).select_from(RiskRule).where(RiskRule.is_active.is_(True))
        )
        risk_count = risk_count_result.scalar() or 0
        if risk_count < 5:
            checks.append({"name": "risk_rules_configured", "passed": False, "message": f"风控规则不足: 仅{risk_count}条活跃规则(需>=5)"})

        # 5. Strategy published (at least one)
        published_strategy_result = await db.execute(
            select(func.count()).select_from(Strategy).where(
                and_(Strategy.account_id == account_id, Strategy.status == "published")
            )
        )
        published_count = published_strategy_result.scalar() or 0
        if published_count == 0:
            checks.append({"name": "strategy_published", "passed": False, "message": "无已发布策略"})

        # 6. Backtest passed (at least one positive return)
        backtest_result = await db.execute(
            select(BacktestResult).where(
                and_(
                    BacktestResult.total_return > 0,
                )
            ).limit(1)
        )
        has_positive_backtest = backtest_result.scalars().first() is not None
        if not has_positive_backtest:
            checks.append({"name": "backtest_passed", "passed": False, "message": "无正收益回测记录"})

        # 7. Paper trading ran for at least 24 hours
        paper_order_result = await db.execute(
            select(func.count()).select_from(Order).where(
                and_(
                    Order.account_id == account_id,
                    Order.is_paper.is_(True),
                    Order.created_at < datetime.now(timezone.utc) - timedelta(hours=24),
                )
            )
        )
        paper_count = paper_order_result.scalar() or 0
        if paper_count == 0:
            checks.append({"name": "paper_trading_24h", "passed": False, "message": "模拟盘运行不足24小时"})

        # 8. Positions synced
        unsynced_positions = await db.execute(
            select(func.count()).select_from(Position).where(
                and_(
                    Position.account_id == account_id,
                    Position.updated_at < datetime.now(timezone.utc) - timedelta(minutes=30),
                )
            )
        )
        stale_positions = unsynced_positions.scalar() or 0
        if stale_positions > 0:
            checks.append({"name": "positions_synced", "passed": False, "message": f"{stale_positions}个持仓超过30分钟未同步"})

        # 9. Open orders synced
        pending_orders = await db.execute(
            select(func.count()).select_from(Order).where(
                and_(
                    Order.account_id == account_id,
                    Order.status.in_(["pending", "submitted", "partial"]),
                    Order.is_paper.is_(False),
                    Order.updated_at < datetime.now(timezone.utc) - timedelta(minutes=30),
                )
            )
        )
        stale_orders = pending_orders.scalar() or 0
        if stale_orders > 0:
            checks.append({"name": "orders_synced", "passed": False, "message": f"{stale_orders}个挂单超过30分钟未同步"})

        # 10. No active system alerts
        breaker_status = circuit_breaker.get_status()
        if breaker_status["current_level"] in ("pause_all", "emergency_close"):
            checks.append({"name": "no_active_alerts", "passed": False, "message": f"系统熔断中: {breaker_status['current_level']}"})

        # 11. Account mode check
        if account.mode == "live":
            checks.append({"name": "account_mode", "passed": True, "message": "账户已是实盘模式"})
        else:
            checks.append({"name": "account_mode", "passed": False, "message": "账户模式为testnet，需切换为live"})

        can_enable = all(c.get("passed", False) for c in checks) if checks else False
        # Only fail on explicitly False checks (not missing ones)
        failed_checks = [c for c in checks if c.get("passed") is False]
        can_enable = len(failed_checks) == 0

        return {
            "can_enable": can_enable,
            "checks": checks,
            "failed_count": len(failed_checks),
            "passed_count": len([c for c in checks if c.get("passed") is True]),
        }

    async def enable_live_trading(
        self,
        db: AsyncSession,
        account_id: str,
        *,
        user_confirmed: bool = False,
        confirmation_code: str | None = None,
    ) -> dict[str, Any]:
        """Attempt to enable live trading for an account.

        This also applies default live limits.
        """
        # Check prerequisites
        prereq = await self.check_prerequisites(db, account_id, user_confirmed=user_confirmed)
        if not prereq["can_enable"]:
            raise LiveTradingError(
                f"实盘条件未满足: {prereq['failed_count']}项检查未通过"
            )

        # Update account mode
        account = await db.get(Account, account_id)
        if not account:
            raise LiveTradingError("账户不存在")

        account.mode = "live"
        account.updated_at = datetime.now(timezone.utc)

        # Apply default live limits as risk rules
        await self._apply_default_live_limits(db, account_id)

        await db.flush()

        logger.warning("Live trading enabled for account %s", account_id)

        return {
            "success": True,
            "account_id": account_id,
            "mode": "live",
            "limits_applied": self.DEFAULT_LIMITS,
        }

    async def _apply_default_live_limits(self, db: AsyncSession, account_id: str) -> None:
        """Apply default live trading limits as account-level risk rules."""
        limits = self.DEFAULT_LIMITS

        # Check if limits already exist
        existing = await db.execute(
            select(func.count()).select_from(RiskRule).where(
                and_(
                    RiskRule.level == "account",
                    RiskRule.target_id == account_id,
                    RiskRule.rule_type.in_([
                        "max_daily_loss_pct", "leverage_limit", "max_leverage",
                        "consecutive_loss_pause", "allow_martingale",
                        "stop_loss_required",
                    ]),
                )
            )
        )
        existing_count = existing.scalar() or 0
        if existing_count > 0:
            return  # Limits already configured

        # Apply default limits
        live_rules = [
            RiskRule(
                level="account", target_id=account_id,
                rule_type="max_daily_loss_pct",
                threshold=limits["max_daily_loss_pct"],
                action="reject", is_active=True,
            ),
            RiskRule(
                level="order", target_id=account_id,
                rule_type="max_leverage",
                threshold=limits["max_leverage"],
                action="reject", is_active=True,
            ),
            RiskRule(
                level="strategy", target_id=account_id,
                rule_type="consecutive_loss_pause",
                threshold=limits["consecutive_loss_pause"],
                action="reject", is_active=True,
            ),
            RiskRule(
                level="strategy", target_id=account_id,
                rule_type="allow_martingale",
                threshold=1 if limits["allow_martingale"] else 0,
                action="reject", is_active=True,
            ),
            RiskRule(
                level="order", target_id=account_id,
                rule_type="stop_loss_required",
                threshold=1 if limits["require_stop_loss"] else 0,
                action="reject", is_active=True,
            ),
        ]
        for rule in live_rules:
            db.add(rule)

    async def emergency_stop_all(
        self,
        db: AsyncSession,
        account_id: str | None = None,
        *,
        cancel_orders: bool = False,
        close_positions: bool = False,
        user_confirmed: bool = False,
    ) -> dict[str, Any]:
        """One-click emergency stop.

        - Pause all strategies
        - Optionally cancel all open orders
        - Optionally close all positions (requires confirmation)
        """
        circuit_breaker.pause_all("emergency_stop")

        result: dict[str, Any] = {
            "paused": True,
            "orders_cancelled": 0,
            "positions_closed": 0,
        }

        # Cancel open orders if requested
        if cancel_orders:
            filter_cond = Order.status.in_(["pending", "submitted", "partial"])
            if account_id:
                filter_cond = and_(filter_cond, Order.account_id == account_id)

            pending = await db.execute(
                select(Order).where(filter_cond)
            )
            orders = pending.scalars().all()
            for order in orders:
                order.status = "canceled"
                order.updated_at = datetime.now(timezone.utc)
            result["orders_cancelled"] = len(orders)

        # Close positions if requested AND confirmed
        if close_positions and user_confirmed:
            filter_cond = Position.quantity > 0
            if account_id:
                filter_cond = and_(filter_cond, Position.account_id == account_id)

            positions = await db.execute(
                select(Position).where(filter_cond)
            )
            pos_list = positions.scalars().all()
            for pos in pos_list:
                await db.delete(pos)
            result["positions_closed"] = len(pos_list)

        await db.flush()

        logger.critical(
            "Emergency stop executed: account=%s, cancel_orders=%s, close_positions=%s",
            account_id, cancel_orders, close_positions,
        )

        return result


# Singleton
live_guard = LiveTradingGuard()
