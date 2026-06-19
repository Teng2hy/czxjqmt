"""Paper trading schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class PaperOrderRequest(BaseModel):
    strategy_id: str = "manual"
    symbol: str = Field(..., min_length=1)
    side: str = Field(..., pattern="^(buy|sell)$")
    order_type: str = Field(default="market", pattern="^(market|limit)$")
    quantity: float = Field(..., gt=0)
    price: float | None = None


class PaperOrderOut(BaseModel):
    id: str
    intent_id: str | None = None
    strategy_id: str | None = None
    account_id: str | None = None
    exchange_order_id: str | None = None
    symbol: str
    side: str
    order_type: str
    quantity: str
    price: str | None = None
    filled_quantity: str
    avg_fill_price: str | None = None
    fee: str | None = None
    status: str
    error_message: str | None = None
    is_paper: bool = True
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class PaperPositionOut(BaseModel):
    id: str
    account_id: str | None = None
    strategy_id: str | None = None
    symbol: str
    side: str
    quantity: str
    entry_price: str
    mark_price: str | None = None
    unrealized_pnl: str | None = None
    leverage: int = 1
    is_paper: bool = True
    opened_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class PaperStateOut(BaseModel):
    positions: list[PaperPositionOut]
    orders: list[PaperOrderOut]
    balance: float
