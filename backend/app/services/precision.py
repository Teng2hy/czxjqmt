"""PrecisionNormalizer — enforce exchange-specific price/quantity precision and limits.

Uses InstrumentRule records (synced from exchange) to normalize order parameters
before submission to the exchange adapter.
"""
from __future__ import annotations

import logging
from decimal import Decimal, ROUND_DOWN, ROUND_UP
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.instrument import InstrumentRule

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class PrecisionError(ValueError):
    """Raised when an order parameter violates instrument rules."""


class PrecisionNormalizer:
    """Normalize and validate price/quantity against instrument rules."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_rules(
        self, exchange_slug: str, symbol: str, market_type: str = "spot"
    ) -> InstrumentRule | None:
        stmt = select(InstrumentRule).where(
            InstrumentRule.exchange_slug == exchange_slug,
            InstrumentRule.symbol == symbol,
            InstrumentRule.market_type == market_type,
            InstrumentRule.is_active.is_(True),
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def normalize_price(
        self,
        exchange_slug: str,
        symbol: str,
        price: float | Decimal,
        market_type: str = "spot",
        rounding: str = "down",
    ) -> Decimal:
        """Round price to exchange tick size."""
        rules = await self.get_rules(exchange_slug, symbol, market_type)
        if rules is None:
            return Decimal(str(price))

        tick = Decimal(str(rules.price_tick))
        price_d = Decimal(str(price))
        mode = ROUND_DOWN if rounding == "down" else ROUND_UP
        normalized = (price_d / tick).to_integral_value(rounding=mode) * tick
        # Strip trailing zeros
        return normalized.normalize()

    async def normalize_quantity(
        self,
        exchange_slug: str,
        symbol: str,
        quantity: float | Decimal,
        market_type: str = "spot",
        rounding: str = "down",
    ) -> Decimal:
        """Round quantity to exchange step size."""
        rules = await self.get_rules(exchange_slug, symbol, market_type)
        if rules is None:
            return Decimal(str(quantity))

        step = Decimal(str(rules.quantity_step))
        qty_d = Decimal(str(quantity))
        mode = ROUND_DOWN if rounding == "down" else ROUND_UP
        normalized = (qty_d / step).to_integral_value(rounding=mode) * step
        return normalized.normalize()

    async def validate_order(
        self,
        exchange_slug: str,
        symbol: str,
        side: str,
        price: float | Decimal | None,
        quantity: float | Decimal,
        market_type: str = "spot",
        leverage: int = 1,
    ) -> dict:
        """Validate order parameters against instrument rules.

        Returns dict with normalized values or raises PrecisionError.
        """
        rules = await self.get_rules(exchange_slug, symbol, market_type)
        result: dict = {"symbol": symbol, "side": side}

        if rules is None:
            result["price"] = Decimal(str(price)) if price else None
            result["quantity"] = Decimal(str(quantity))
            result["leverage"] = leverage
            return result

        # Normalize quantity
        norm_qty = await self.normalize_quantity(exchange_slug, symbol, quantity, market_type)
        if norm_qty < Decimal(str(rules.min_quantity)):
            raise PrecisionError(
                f"Quantity {norm_qty} below minimum {rules.min_quantity} "
                f"for {symbol} on {exchange_slug}"
            )
        if norm_qty > Decimal(str(rules.max_quantity)):
            raise PrecisionError(
                f"Quantity {norm_qty} above maximum {rules.max_quantity} "
                f"for {symbol} on {exchange_slug}"
            )
        result["quantity"] = norm_qty

        # Normalize price (if limit order)
        if price is not None:
            norm_price = await self.normalize_price(exchange_slug, symbol, price, market_type)
            notional = norm_price * norm_qty
            if notional < Decimal(str(rules.min_notional)):
                raise PrecisionError(
                    f"Notional value {notional} below minimum {rules.min_notional} "
                    f"for {symbol} on {exchange_slug}"
                )
            result["price"] = norm_price
        else:
            result["price"] = None

        # Validate leverage
        if leverage > rules.max_leverage:
            raise PrecisionError(
                f"Leverage {leverage}x exceeds maximum {rules.max_leverage}x "
                f"for {symbol} on {exchange_slug}"
            )
        result["leverage"] = leverage

        return result
