"""Symbol mapping and precision normalization.

Responsibilities:
1. Standardize trading pair format across exchanges (BTC/USDT)
2. Convert exchange-specific formats (BTC_USDT → BTC/USDT)
3. Normalize price/quantity precision using exchange rules
4. Validate order parameters against instrument rules
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_DOWN
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Symbol Mapper
# ---------------------------------------------------------------------------

class SymbolMapper:
    """Convert between standardized and exchange-specific symbol formats."""

    # Gate.io format mapping
    GATE_SPOT_SEP = "_"
    GATE_FUTURES_SEP = "_"
    STANDARD_SEP = "/"

    @staticmethod
    def to_standard(exchange_symbol: str, exchange_slug: str = "gate") -> str:
        """Convert exchange format → standard format.

        Examples:
            BTC_USDT → BTC/USDT
            BTC_USDT:USDT → BTC/USDT:USDT  (futures)
        """
        if exchange_slug == "gate":
            # Futures: BTC_USDT:USDT → BTC/USDT:USDT
            if ":" in exchange_symbol:
                base_part, settle = exchange_symbol.split(":", 1)
                parts = base_part.split(SymbolMapper.GATE_SPOT_SEP)
                if len(parts) == 2:
                    return f"{parts[0]}/{parts[1]}:{settle}"
            # Spot: BTC_USDT → BTC/USDT
            parts = exchange_symbol.split(SymbolMapper.GATE_SPOT_SEP)
            if len(parts) == 2:
                return f"{parts[0]}/{parts[1]}"
        return exchange_symbol

    @staticmethod
    def to_exchange(standard_symbol: str, exchange_slug: str = "gate") -> str:
        """Convert standard format → exchange format.

        Examples:
            BTC/USDT → BTC_USDT
            BTC/USDT:USDT → BTC_USDT:USDT
        """
        if exchange_slug == "gate":
            # Futures: BTC/USDT:USDT → BTC_USDT:USDT
            if ":" in standard_symbol:
                base_part, settle = standard_symbol.split(":", 1)
                parts = base_part.split(SymbolMapper.STANDARD_SEP)
                if len(parts) == 2:
                    return f"{parts[0]}_{parts[1]}:{settle}"
            # Spot: BTC/USDT → BTC_USDT
            parts = standard_symbol.split(SymbolMapper.STANDARD_SEP)
            if len(parts) == 2:
                return f"{parts[0]}_{parts[1]}"
        return standard_symbol

    @staticmethod
    def get_base(standard_symbol: str) -> str:
        """Extract base currency. BTC/USDT → BTC"""
        base_part = standard_symbol.split(":")[0]
        return base_part.split("/")[0]

    @staticmethod
    def get_quote(standard_symbol: str) -> str:
        """Extract quote currency. BTC/USDT → USDT"""
        base_part = standard_symbol.split(":")[0]
        parts = base_part.split("/")
        return parts[1] if len(parts) > 1 else ""


# ---------------------------------------------------------------------------
# Precision Normalizer
# ---------------------------------------------------------------------------

@dataclass
class InstrumentRules:
    """Precision and limit rules for a trading pair."""
    symbol: str = ""
    exchange_slug: str = ""
    market_type: str = "spot"
    price_precision: int = 8
    quantity_precision: int = 8
    price_tick: Decimal = Decimal("0.00000001")
    quantity_step: Decimal = Decimal("0.00000001")
    min_quantity: Decimal = Decimal("0")
    min_notional: Decimal = Decimal("0")
    max_quantity: Decimal = Decimal("999999999")
    max_leverage: int = 1
    contract_size: Decimal = Decimal("1")
    raw_info: dict = field(default_factory=dict)


class PrecisionNormalizer:
    """Normalize prices and quantities to exchange-required precision."""

    @staticmethod
    def normalize_price(
        price: Decimal | float | str,
        rules: InstrumentRules,
    ) -> Decimal:
        """Round price to valid tick size (ROUND DOWN)."""
        price = Decimal(str(price))
        if rules.price_tick > 0:
            # Round down to nearest tick
            rounded = (price / rules.price_tick).to_integral_value(rounding=ROUND_DOWN) * rules.price_tick
            return rounded.quantize(rules.price_tick)
        return price

    @staticmethod
    def normalize_quantity(
        quantity: Decimal | float | str,
        rules: InstrumentRules,
    ) -> Decimal:
        """Round quantity to valid step size (ROUND DOWN)."""
        quantity = Decimal(str(quantity))
        if rules.quantity_step > 0:
            rounded = (quantity / rules.quantity_step).to_integral_value(rounding=ROUND_DOWN) * rules.quantity_step
            return rounded.quantize(rules.quantity_step)
        return quantity

    @staticmethod
    def validate_order(
        side: str,
        price: Decimal | float | str,
        quantity: Decimal | float | str,
        rules: InstrumentRules,
        leverage: int = 1,
    ) -> list[str]:
        """Validate order parameters against instrument rules.

        Returns:
            List of error messages. Empty list means valid.
        """
        errors: list[str] = []
        price = Decimal(str(price))
        quantity = Decimal(str(quantity))

        if quantity < rules.min_quantity:
            errors.append(
                f"Quantity {quantity} below minimum {rules.min_quantity} "
                f"for {rules.symbol}"
            )

        notional = price * quantity
        if notional < rules.min_notional:
            errors.append(
                f"Notional value {notional} below minimum {rules.min_notional} "
                f"for {rules.symbol}"
            )

        if quantity > rules.max_quantity:
            errors.append(
                f"Quantity {quantity} above maximum {rules.max_quantity} "
                f"for {rules.symbol}"
            )

        if leverage > rules.max_leverage:
            errors.append(
                f"Leverage {leverage}x exceeds maximum {rules.max_leverage}x "
                f"for {rules.symbol}"
            )

        return errors

    @staticmethod
    def rules_from_ccxt_market(market_info: dict, exchange_slug: str = "gate") -> InstrumentRules:
        """Build InstrumentRules from ccxt market info dict."""
        precision = market_info.get("precision", {}) or {}
        limits = market_info.get("limits", {}) or {}

        price_precision = precision.get("price", 8) or 8
        quantity_precision = precision.get("amount", 8) or 8

        # Calculate tick/step from precision
        price_tick = Decimal("1") / (Decimal("10") ** int(price_precision))
        quantity_step = Decimal("1") / (Decimal("10") ** int(quantity_precision))

        limit_amount = limits.get("amount", {}) or {}
        limit_cost = limits.get("cost", {}) or {}
        limit_leverage = limits.get("leverage", {}) or {}

        return InstrumentRules(
            symbol=market_info.get("symbol", ""),
            exchange_slug=exchange_slug,
            market_type="swap" if market_info.get("swap") else "spot",
            price_precision=int(price_precision),
            quantity_precision=int(quantity_precision),
            price_tick=price_tick,
            quantity_step=quantity_step,
            min_quantity=Decimal(str(limit_amount.get("min", 0) or 0)),
            max_quantity=Decimal(str(limit_amount.get("max", 999999999) or 999999999)),
            min_notional=Decimal(str(limit_cost.get("min", 0) or 0)),
            max_leverage=int(limit_leverage.get("max", 1) or 1),
            contract_size=Decimal(str(market_info.get("contractSize", 1) or 1)),
            raw_info=market_info,
        )
