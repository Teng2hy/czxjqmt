"""Position and balance sync service.

Syncs positions and balances from exchanges into the local DB.
Supports multi-account, multi-exchange sync.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, and_, update, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decrypt
from app.models.account import Account, ApiKey
from app.models.exchange import Exchange
from app.models.position import Position
from app.models.order import Order
from app.exchanges import get_adapter_with_creds, get_adapter

logger = logging.getLogger(__name__)
settings = get_settings()


async def _get_authenticated_adapter(
    db: AsyncSession, account: Account, exchange: Exchange
):
    """Build an authenticated adapter for the account."""
    result = await db.execute(
        select(ApiKey).where(ApiKey.account_id == account.id)
    )
    api_key_record = result.scalars().first()
    if not api_key_record:
        raise ValueError(f"No API key for account {account.id}")

    raw_key = decrypt(api_key_record.encrypted_key, settings.encryption_key)
    raw_secret = decrypt(api_key_record.encrypted_secret, settings.encryption_key)

    is_testnet = account.mode == "testnet"
    adapter = get_adapter_with_creds(
        exchange.slug, raw_key, raw_secret, testnet=is_testnet
    )
    if adapter is None:
        raise ValueError(f"No adapter for exchange: {exchange.slug}")
    return adapter


async def sync_positions(
    db: AsyncSession,
    account_id: str,
) -> list[dict]:
    """Fetch current positions from exchange and sync to DB.

    For futures accounts, fetches open positions.
    For spot accounts, derives positions from balance.
    """
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if account is None:
        raise ValueError(f"Account not found: {account_id}")

    exchange = await db.get(Exchange, account.exchange_id)
    if not exchange:
        raise ValueError(f"Exchange not found for account {account_id}")

    adapter = await _get_authenticated_adapter(db, account, exchange)

    try:
        # Fetch positions from exchange
        exchange_positions = await adapter.fetch_positions()
        synced = []

        # Clear old positions for this account
        # We'll upsert instead of delete-all to avoid flicker
        existing_result = await db.execute(
            select(Position).where(Position.account_id == account_id)
        )
        existing_positions = {p.symbol: p for p in existing_result.scalars().all()}
        synced_symbols = set()

        for pos_data in exchange_positions:
            symbol = pos_data.symbol
            if not symbol:
                continue

            quantity = float(pos_data.quantity)
            if quantity == 0:
                # Remove zero-quantity position
                if symbol in existing_positions:
                    await db.delete(existing_positions[symbol])
                continue

            synced_symbols.add(symbol)
            pos_row = {
                "account_id": account_id,
                "symbol": symbol,
                "side": pos_data.side,
                "quantity": quantity,
                "entry_price": float(pos_data.entry_price),
                "mark_price": float(pos_data.mark_price) if pos_data.mark_price else None,
                "unrealized_pnl": float(pos_data.unrealized_pnl) if pos_data.unrealized_pnl else None,
                "leverage": pos_data.leverage,
                "is_paper": False,
                "updated_at": datetime.now(timezone.utc),
            }

            if symbol in existing_positions:
                # Update existing
                existing = existing_positions[symbol]
                for key, value in pos_row.items():
                    if key != "account_id":
                        setattr(existing, key, value)
            else:
                # Create new
                new_pos = Position(**pos_row)
                db.add(new_pos)

            synced.append(pos_row)

        # Remove positions that no longer exist on exchange
        for symbol, pos in existing_positions.items():
            if symbol not in synced_symbols:
                await db.delete(pos)

        await db.flush()
        logger.info("Synced %d positions for account %s", len(synced), account_id)
        return synced
    finally:
        await adapter.close()


async def sync_balance(
    db: AsyncSession,
    account_id: str,
) -> dict[str, Any]:
    """Fetch account balance from exchange and update account record."""
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if account is None:
        raise ValueError(f"Account not found: {account_id}")

    exchange = await db.get(Exchange, account.exchange_id)
    if not exchange:
        raise ValueError(f"Exchange not found for account {account_id}")

    adapter = await _get_authenticated_adapter(db, account, exchange)

    try:
        balance = await adapter.fetch_balance()

        # Convert Decimal to float for JSON serialization
        balance_data = {
            "total": {k: float(v) for k, v in balance.total.items()},
            "free": {k: float(v) for k, v in balance.free.items()},
            "used": {k: float(v) for k, v in balance.used.items()},
            "timestamp": balance.timestamp,
        }

        # Update account balance_json
        account.balance_json = balance_data
        account.updated_at = datetime.now(timezone.utc)
        await db.flush()

        logger.info("Synced balance for account %s", account_id)
        return balance_data
    finally:
        await adapter.close()


async def sync_order_status(
    db: AsyncSession,
    account_id: str,
) -> list[dict]:
    """Sync pending orders' status from exchange.

    Only syncs orders that are in pending/submitted/partial state.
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

    account = await db.get(Account, account_id)
    if not account:
        raise ValueError(f"Account not found: {account_id}")

    exchange = await db.get(Exchange, account.exchange_id)
    adapter = await _get_authenticated_adapter(db, account, exchange)

    try:
        synced = []
        for order in pending_orders:
            if not order.exchange_order_id:
                continue

            try:
                order_info = await adapter.fetch_order(
                    order_id=order.exchange_order_id,
                    symbol=order.symbol,
                )
            except Exception as e:
                logger.warning("Failed to fetch order %s: %s", order.exchange_order_id, e)
                continue

            # Map ccxt status to internal
            ccxt_status = order_info.get("status", "")
            status_map = {
                "open": "submitted",
                "closed": "filled",
                "canceled": "canceled",
                "cancelled": "canceled",
                "rejected": "rejected",
                "expired": "canceled",
            }
            new_status = status_map.get(ccxt_status, order.status)

            # Only allow valid transitions
            from app.execution import can_transition
            if can_transition(order.status, new_status):
                order.status = new_status

            order.filled_quantity = float(order_info.get("filled", order.filled_quantity or 0))
            order.avg_fill_price = float(order_info.get("average", order.avg_fill_price or 0))
            fee_info = order_info.get("fee", {})
            if isinstance(fee_info, dict):
                order.fee = float(fee_info.get("cost", order.fee or 0))
            order.updated_at = datetime.now(timezone.utc)

            synced.append({
                "order_id": str(order.id),
                "exchange_order_id": order.exchange_order_id,
                "status": new_status,
                "filled_quantity": order.filled_quantity,
            })

        await db.flush()
        logger.info("Synced %d orders for account %s", len(synced), account_id)
        return synced
    finally:
        await adapter.close()
