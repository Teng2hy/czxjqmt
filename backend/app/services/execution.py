"""Execution service — full order lifecycle management.

Orchestrates the complete flow:
  1. Receive OrderIntent (from strategy / manual)
  2. Evaluate risk (5-layer)
  3. Normalize precision (InstrumentRules)
  4. Submit order to exchange (or paper broker)
  5. Update order status in DB
  6. Record audit events
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decrypt
from app.execution import can_transition, transition
from app.models.account import Account, ApiKey
from app.models.exchange import Exchange
from app.models.order import OrderIntent, Order
from app.models.position import Position
from app.models.audit import AuditLog
from app.risk import evaluate_risk, RiskAction
from app.exchanges import get_adapter_with_creds
from app.services.precision import PrecisionNormalizer, PrecisionError
from app.services.symbol import SymbolMapper
from app.paper import PaperBroker

logger = logging.getLogger(__name__)
settings = get_settings()


class ExecutionError(Exception):
    """Raised when order execution fails."""


class ExecutionService:
    """Orchestrates the complete order execution flow."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._precision = PrecisionNormalizer(db)
        # In-memory paper broker (per-service instance)
        self._paper_broker = PaperBroker()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def submit_order(
        self,
        *,
        strategy_id: str | None = None,
        account_id: str,
        symbol: str,
        side: str,
        order_type: str = "market",
        quantity: float,
        price: float | None = None,
        is_paper: bool = False,
        market_type: str = "spot",
        leverage: int = 1,
        params: dict | None = None,
    ) -> Order:
        """Submit a new order through the full execution pipeline.

        Steps:
          1. Create OrderIntent
          2. Evaluate risk
          3. Normalize precision
          4. Submit to exchange or paper broker
          5. Create Order record
          6. Record audit log
        """
        # ---- Step 1: Create OrderIntent ----
        intent = OrderIntent(
            strategy_id=strategy_id,
            account_id=account_id,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            risk_status="pending",
        )
        self._db.add(intent)
        await self._db.flush()

        # ---- Step 2: Risk evaluation ----
        risk_context = await self._build_risk_context(account_id, symbol, side, quantity)
        risk_result = await evaluate_risk(self._db, intent, risk_context)

        if risk_result.action == RiskAction.REJECT:
            # Risk rejected — still create an Order record as rejected
            order = Order(
                intent_id=intent.id,
                strategy_id=strategy_id,
                account_id=account_id,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                status="rejected",
                error_message=f"风控拒绝: {'; '.join(risk_result.reasons)}",
                is_paper=is_paper,
            )
            self._db.add(order)
            await self._log_audit(
                "order_rejected_by_risk", "order_intent", intent.id,
                {"reasons": risk_result.reasons, "symbol": symbol, "side": side, "quantity": quantity},
            )
            await self._db.flush()
            return order

        # ---- Step 3: Precision normalization ----
        account = await self._db.get(Account, account_id)
        if not account:
            raise ExecutionError(f"Account not found: {account_id}")

        exchange = await self._db.get(Exchange, account.exchange_id)
        if not exchange:
            raise ExecutionError(f"Exchange not found for account")

        normalized = await self._normalize_order(
            exchange.slug, symbol, side, price, quantity, market_type, leverage
        )

        # ---- Step 4: Submit order ----
        if is_paper:
            order = await self._submit_paper_order(
                intent_id=intent.id,
                strategy_id=strategy_id,
                account_id=account_id,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=float(normalized["quantity"]),
                price=float(normalized["price"]) if normalized.get("price") else None,
            )
        else:
            order = await self._submit_live_order(
                intent_id=intent.id,
                strategy_id=strategy_id,
                account_id=account_id,
                account=account,
                exchange=exchange,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=float(normalized["quantity"]),
                price=float(normalized["price"]) if normalized.get("price") else None,
                market_type=market_type,
                leverage=leverage,
                params=params,
            )

        # ---- Step 5: Audit log ----
        await self._log_audit(
            "order_submitted", "order", order.id,
            {
                "symbol": symbol, "side": side, "order_type": order_type,
                "quantity": str(normalized["quantity"]),
                "price": str(normalized.get("price")),
                "is_paper": is_paper,
                "exchange_order_id": order.exchange_order_id,
                "risk_action": risk_result.action.value,
            },
        )

        await self._db.flush()
        return order

    async def cancel_order(self, order_id: str) -> Order:
        """Cancel an existing order."""
        order = await self._db.get(Order, order_id)
        if not order:
            raise ExecutionError(f"Order not found: {order_id}")

        if not can_transition(order.status, "canceled"):
            raise ExecutionError(
                f"Cannot cancel order in status '{order.status}'"
            )

        if order.is_paper:
            # Paper orders just mark as canceled
            order.status = "canceled"
            order.updated_at = datetime.now(timezone.utc)
        else:
            # Cancel on exchange
            account = await self._db.get(Account, order.account_id)
            if not account:
                raise ExecutionError("Account not found for order")

            exchange = await self._db.get(Exchange, account.exchange_id)
            adapter = await self._get_authenticated_adapter(account, exchange)

            try:
                result = await adapter.cancel_order(
                    order.exchange_order_id, order.symbol
                )
                order.status = "canceled"
                order.updated_at = datetime.now(timezone.utc)
            except Exception as e:
                order.status = "error"
                order.error_message = f"Cancel failed: {str(e)}"
                order.updated_at = datetime.now(timezone.utc)
            finally:
                await adapter.close()

        await self._log_audit(
            "order_cancelled", "order", order_id,
            {"symbol": order.symbol, "is_paper": order.is_paper},
        )
        await self._db.flush()
        return order

    async def sync_order_status(self, order_id: str) -> Order:
        """Sync a single order's status from the exchange."""
        order = await self._db.get(Order, order_id)
        if not order:
            raise ExecutionError(f"Order not found: {order_id}")

        if order.is_paper or not order.exchange_order_id:
            return order

        if is_terminal(order.status):
            return order

        account = await self._db.get(Account, order.account_id)
        exchange = await self._db.get(Exchange, account.exchange_id)
        adapter = await self._get_authenticated_adapter(account, exchange)

        try:
            order_info = await adapter.fetch_order(order.exchange_order_id, order.symbol)
            new_status = _ccxt_status_to_internal(order_info.get("status", order.status))

            if can_transition(order.status, new_status):
                order.status = new_status

            order.filled_quantity = float(order_info.get("filled", order.filled_quantity or 0))
            order.avg_fill_price = float(order_info.get("average", order.avg_fill_price or 0))
            fee_info = order_info.get("fee", {})
            if fee_info and isinstance(fee_info, dict):
                order.fee = float(fee_info.get("cost", order.fee or 0))
            order.updated_at = datetime.now(timezone.utc)

            # Update position if order is filled
            if new_status == "filled":
                await self._update_position_from_order(order)
                await self._log_audit(
                    "order_filled", "order", order_id,
                    {"symbol": order.symbol, "filled_quantity": str(order.filled_quantity)},
                )

        except Exception as e:
            logger.error("Failed to sync order %s: %s", order_id, e)
            order.error_message = f"Sync failed: {str(e)}"
            order.updated_at = datetime.now(timezone.utc)
        finally:
            await adapter.close()

        await self._db.flush()
        return order

    async def sync_all_pending_orders(self, account_id: str) -> list[dict]:
        """Sync all pending orders for an account."""
        result = await self._db.execute(
            select(Order).where(
                and_(
                    Order.account_id == account_id,
                    Order.status.in_(["pending", "submitted", "partial"]),
                    Order.is_paper == False,
                    Order.exchange_order_id.isnot(None),
                )
            )
        )
        pending = result.scalars().all()
        synced = []
        for order in pending:
            try:
                updated = await self.sync_order_status(str(order.id))
                synced.append({
                    "order_id": str(updated.id),
                    "status": updated.status,
                    "filled_quantity": updated.filled_quantity,
                })
            except Exception as e:
                logger.warning("Failed to sync order %s: %s", order.id, e)
                synced.append({
                    "order_id": str(order.id),
                    "error": str(e),
                })
        return synced

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _build_risk_context(
        self, account_id: str, symbol: str, side: str, quantity: float
    ) -> dict[str, Any]:
        """Build context dict for risk evaluation."""
        # Count today's orders
        from sqlalchemy import func
        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        daily_count = await self._db.execute(
            select(func.count()).select_from(Order).where(
                and_(
                    Order.account_id == account_id,
                    Order.created_at >= today_start,
                )
            )
        )
        daily_trades = daily_count.scalar() or 0

        # Count open positions
        open_positions = await self._db.execute(
            select(func.count()).select_from(Position).where(
                and_(
                    Position.account_id == account_id,
                )
            )
        )
        strategy_positions = open_positions.scalar() or 0

        # Calculate current position size for this symbol
        pos_result = await self._db.execute(
            select(Position).where(
                and_(
                    Position.account_id == account_id,
                    Position.symbol == symbol,
                )
            )
        )
        existing_pos = pos_result.scalar_one_or_none()
        symbol_position_size = float(existing_pos.quantity) if existing_pos else 0.0

        return {
            "account_daily_trades": daily_trades,
            "account_daily_loss": 0.0,
            "strategy_open_positions": strategy_positions,
            "symbol_position_size": symbol_position_size,
            "exchange_position_ratio": 0.0,
            "price_deviation_pct": 0.0,
        }

    async def _normalize_order(
        self,
        exchange_slug: str,
        symbol: str,
        side: str,
        price: float | None,
        quantity: float,
        market_type: str,
        leverage: int,
    ) -> dict:
        """Normalize order params via PrecisionNormalizer."""
        try:
            return await self._precision.validate_order(
                exchange_slug, symbol, side, price, quantity,
                market_type=market_type, leverage=leverage,
            )
        except PrecisionError as e:
            logger.warning("Precision error for %s %s: %s", symbol, side, e)
            # Return un-normalized values as fallback
            return {
                "symbol": symbol,
                "side": side,
                "price": Decimal(str(price)) if price else None,
                "quantity": Decimal(str(quantity)),
                "leverage": leverage,
            }

    async def _submit_paper_order(
        self,
        *,
        intent_id: str | None,
        strategy_id: str | None,
        account_id: str,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None,
    ) -> Order:
        """Submit order to paper broker."""
        paper_result = self._paper_broker.submit_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )

        order = Order(
            intent_id=intent_id,
            strategy_id=strategy_id,
            account_id=account_id,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            filled_quantity=float(paper_result.get("filled_quantity", quantity)),
            avg_fill_price=float(paper_result.get("avg_fill_price", price or 0)),
            fee=float(paper_result.get("fee", 0)),
            status="filled" if paper_result.get("status") == "filled" else "submitted",
            is_paper=True,
        )
        self._db.add(order)
        return order

    async def _submit_live_order(
        self,
        *,
        intent_id: str | None,
        strategy_id: str | None,
        account_id: str,
        account: Account,
        exchange: Exchange,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None,
        market_type: str,
        leverage: int,
        params: dict | None = None,
    ) -> Order:
        """Submit order to live exchange (or TestNet)."""
        adapter = await self._get_authenticated_adapter(account, exchange)

        try:
            # Set leverage for futures
            if market_type in ("futures", "swap") and leverage > 1:
                try:
                    await adapter.set_leverage(symbol, leverage, market_type=market_type)
                except Exception as e:
                    logger.warning("Failed to set leverage for %s: %s", symbol, e)

            # Convert symbol format for exchange
            exchange_symbol = SymbolMapper.to_exchange(symbol, exchange.slug)

            # Submit order
            result = await adapter.create_order(
                exchange_symbol, side, order_type, quantity, price,
                market_type=market_type, params=params,
            )

            # Create Order record
            ccxt_status = result.get("status", "submitted")
            internal_status = _ccxt_status_to_internal(ccxt_status)

            order = Order(
                intent_id=intent_id,
                strategy_id=strategy_id,
                account_id=account_id,
                exchange_order_id=str(result.get("id", "")),
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                filled_quantity=float(result.get("filled", 0) or 0),
                avg_fill_price=float(result.get("average", 0) or 0),
                fee=float((result.get("fee") or {}).get("cost", 0) or 0) if isinstance(result.get("fee"), dict) else 0,
                status=internal_status,
                is_paper=False,
            )
            self._db.add(order)
            return order

        except Exception as e:
            logger.error("Order submission failed: %s", e)
            # Create Order record as error
            order = Order(
                intent_id=intent_id,
                strategy_id=strategy_id,
                account_id=account_id,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                status="error",
                error_message=str(e),
                is_paper=False,
            )
            self._db.add(order)
            return order
        finally:
            await adapter.close()

    async def _get_authenticated_adapter(
        self, account: Account, exchange: Exchange
    ):
        """Build an authenticated exchange adapter for the account."""
        # Fetch encrypted API key
        result = await self._db.execute(
            select(ApiKey).where(ApiKey.account_id == account.id)
        )
        api_key_record = result.scalars().first()
        if not api_key_record:
            raise ExecutionError(f"No API key found for account {account.id}")

        # Decrypt credentials
        raw_key = decrypt(api_key_record.encrypted_key, settings.encryption_key)
        raw_secret = decrypt(api_key_record.encrypted_secret, settings.encryption_key)

        is_testnet = account.mode == "testnet"
        adapter = get_adapter_with_creds(
            exchange.slug, raw_key, raw_secret, testnet=is_testnet
        )
        if adapter is None:
            raise ExecutionError(f"No adapter registered for exchange: {exchange.slug}")
        return adapter

    async def _update_position_from_order(self, order: Order) -> None:
        """Update position after an order is filled."""
        if order.order_type == "sell":
            # Reduce or close position
            pos_result = await self._db.execute(
                select(Position).where(
                    and_(
                        Position.account_id == order.account_id,
                        Position.symbol == order.symbol,
                        Position.side == "long",
                    )
                )
            )
            pos = pos_result.scalar_one_or_none()
            if pos:
                remaining = float(pos.quantity) - order.filled_quantity
                if remaining <= 0:
                    await self._db.delete(pos)
                else:
                    pos.quantity = remaining
                    pos.updated_at = datetime.now(timezone.utc)
        else:
            # Open or increase position
            pos_result = await self._db.execute(
                select(Position).where(
                    and_(
                        Position.account_id == order.account_id,
                        Position.symbol == order.symbol,
                        Position.side == "long",
                    )
                )
            )
            pos = pos_result.scalar_one_or_none()
            if pos:
                # Increase position
                total_qty = float(pos.quantity) + order.filled_quantity
                total_cost = float(pos.entry_price) * float(pos.quantity) + (order.avg_fill_price or 0) * order.filled_quantity
                pos.quantity = total_qty
                pos.entry_price = total_cost / total_qty if total_qty > 0 else 0
                pos.updated_at = datetime.now(timezone.utc)
            else:
                # New position
                new_pos = Position(
                    account_id=order.account_id,
                    strategy_id=order.strategy_id,
                    symbol=order.symbol,
                    side="long",
                    quantity=order.filled_quantity,
                    entry_price=order.avg_fill_price or 0,
                    is_paper=order.is_paper,
                )
                self._db.add(new_pos)

    async def _log_audit(
        self,
        action: str,
        resource_type: str,
        resource_id: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        """Record an audit log entry."""
        log = AuditLog(
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail_json=detail or {},
        )
        self._db.add(log)


# ------------------------------------------------------------------
# Utility functions
# ------------------------------------------------------------------

def _ccxt_status_to_internal(ccxt_status: str) -> str:
    """Map ccxt order status to internal status."""
    mapping = {
        "open": "submitted",
        "closed": "filled",
        "canceled": "canceled",
        "cancelled": "canceled",
        "rejected": "rejected",
        "expired": "canceled",
        "partial": "partial",
        "partial_fill": "partial",
    }
    return mapping.get(ccxt_status, ccxt_status)


def is_terminal(status: str) -> bool:
    """Check if order status is terminal."""
    return status in ("filled", "canceled", "rejected", "error")
