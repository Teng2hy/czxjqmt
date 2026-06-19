"""Schemas for instrument rules and symbol mapping."""
from __future__ import annotations

from pydantic import BaseModel, Field


class InstrumentRuleOut(BaseModel):
    """Instrument rule response."""
    id: str
    exchange_slug: str
    symbol: str
    market_type: str
    price_precision: int
    quantity_precision: int
    price_tick: float
    quantity_step: float
    min_quantity: float
    min_notional: float
    max_quantity: float
    max_leverage: int
    contract_size: float
    is_active: bool
    synced_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None

    model_config = {"from_attributes": True}


class SymbolMapRequest(BaseModel):
    """Request to map a symbol."""
    symbol: str
    exchange_slug: str
    market_type: str = "spot"


class SymbolMapResponse(BaseModel):
    """Symbol mapping result."""
    standard_symbol: str
    exchange_symbol: str
    market_type: str


class PrecisionCheckRequest(BaseModel):
    """Request to check/normalize price and quantity."""
    exchange_slug: str
    symbol: str
    market_type: str = "spot"
    price: float
    quantity: float
    side: str = "buy"


class PrecisionCheckResponse(BaseModel):
    """Precision check result."""
    original_price: float
    normalized_price: float
    original_quantity: float
    normalized_quantity: float
    price_modified: bool
    quantity_modified: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SyncInstrumentRulesRequest(BaseModel):
    """Request to sync instrument rules from exchange."""
    exchange_slug: str
    market_type: str = "spot"


class SyncInstrumentRulesResponse(BaseModel):
    """Response for instrument rules sync."""
    exchange_slug: str
    market_type: str
    rules_synced: int
    rules_updated: int
