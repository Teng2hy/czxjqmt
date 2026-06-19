"""Position and balance sync service.

Syncs positions and balances from exchanges into the local DB.
Supports multi-account, multi-exchange sync.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, and_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.position import Position
from app.models.order import Order
from app.exchanges import get_adapter

logger = logging.getLogger(__name__)


async def sync_positions(
    db: AsyncSession,
    account_id: str,
) -> list[dict]:
    """Fetch current positions from exchange and sync to DB.

    For futures accounts, fetches open positions.
    For spot accounts, fetches balance and derives positions.
    """
    # Load account
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if account is None:
        raise ValueError(f"Account not found: {account_id}")

    # Load exchange adapter
    adapter = get_adapter(account.exchange_slug)
    if adapter is None:
        raise ValueError(f"Exchange adapter not found: {account.exchange_slug}")

    # Fetch positions from exchange
    exchange_positions = await adapter.fetch_positions(account_id=account_id)
    synced = []

    for pos_data in exchange_positions:
        symbol = pos_data["symbol"]
        side = pos_data.get("side", "long")
        quantity = Decimal(str(pos_data["quantity"]))
        entry_price = Decimal(str(pos_data.get("entry_price", 0)))
        mark_price = Decimal(str(pos_data.get("mark_price", 0)))
        unrealized_pnl = Decimal(str(pos_data.get("unrealized_pnl", 0)))
        leverage = pos_data.get("leverage", 1)

        if quantity == 0:
            # Close position if quantity is 0
            await db.execute(
                update(Position)
                .where(and_(Position.account_id == account_id, Position.symbol == symbol))
                .values(is_active=False, updated_at=datetime.now(timezone.utc))
            )
            continue

        # Upsert position
        row = {
            "account_id": account_id,
            "strategy_id": pos_data.get("strategy_id"),
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "entry_price": entry_price,
            "mark_price": mark_price,
            "unrealized_pnl": unrealized_pnl,
            "leverage": leverage,
            "is_active": True,
            "is_paper": False,
            "updated_at": datetime.now(timezone.utc),
        }

        stmt = pg_insert(Position).values(row)
        stmt = stmt.on_conflict_do_update(
            constraint="positions_account_id_symbol_key" if False else None,
            index_elements=["account_id", "symbol"],
            set_={
                "side": stmt.excluded.side,
                "quantity": stmt.excluded.quantity,
                "entry_price": stmt.excluded.entry_price,
                "mark_price": stmt.excluded.mark_price,
                "unrealized_pnl": stmt.excluded.unrealized_pnl,
                "leverage": stmt.excluded.leverage,
                "is_active": True,
                "updated_at": stmt.excluded.updated_at,
            },
        )
        try:
            await db.execute(stmt)
        except Exception:
            # Fallback: update existing
            await db.execute(
                update(Position)
                .where(and_(Position.account_id == account_id, Position.symbol == symbol))
                .values(**{k: v for k, v in row.items() if k != "account_id"})
            )

        synced.append(row)

    await db.flush()
    logger.info("Synced %d positions for account %s", len(synced), account_id)
    return synced


async def sync_balance(
    db: AsyncSession,
    account_id: str,
) -> dict[str, Any]:
    """Fetch account balance from exchange and update account record."""
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if account is None:
        raise ValueError(f"Account not found: {account_id}")

    adapter = get_adapter(account.exchange_slug)
    if adapter is None:
        raise ValueError(f"Exchange adapter not found: {account.exchange_slug}")

    balance = await adapter.fetch_balance(account_id=account_id)

    # Update account balance_json
    account.balance_json = balance
    account.updated_at = datetime.now(timezone.utc)
    await db.flush()

    logger.info("Synced balance for account %s", account_id)
    return balance


async def sync_order_status(
    db: AsyncSession,
    account_id: str,
) -> list[dict]:
    """Sync pending orders' status from exchange.

    Only syncs orders that are in pending/partial state.
    """
    # Find pending orders
    result = await db.execute(
        select(Order).where(
            and_(
                Order.account_id == account_id,
                Order.status.in_(["pending", "submitted", "partial"]),
                Order.is_paper == False,
            )
        )
    )
    pending_orders = result.scalars().all()

    if not pending_orders:
        return []

    adapter = get_adapter(account.exchange_slug)
    if adapter is None:
        raise ValueError(f"Exchange adapter not found: {account.exchange_slug}")

    synced = []
    for order in pending_orders:
        if not order.exchange_order_id:
            continue

        try:
            order_info = await adapter.fetch_order(
                order_id=order.exchange_order_id,
                symbol=order.symbol,
                account_id=account_id,
            )
        except Exception as e:
            logger.warning("Failed to fetch order %s: %s", order.exchange_order_id, e)
            continue

        # Update order status
        new_status = order_info.get("status", order.status)
        filled_qty = Decimal(str(order_info.get("filled", order.filled_quantity or 0)))
        avg_price = Decimal(str(order_info.get("average", order.avg_fill_price or 0)))
        fee = Decimal(str(order_info.get("fee", 0)))

        order.status = new_status
        order.filled_quantity = filled_qty
        order.avg_fill_price = avg_price
        order.fee = fee
        order.updated_at = datetime.now(timezone.utc)

        if new_status in ("filled", "canceled", "rejected", "expired"):
            order.completed_at = datetime.now(timezone.utc)

        synced.append({
            "order_id": str(order.id),
            "exchange_order_id": order.exchange_order_id,
            "status": new_status,
            "filled_quantity": str(filled_qty),
        })

    await db.flush()
    logger.info("Synced %d orders for account %s", len(synced), account_id)
    return synced
