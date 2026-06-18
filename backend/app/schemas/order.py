"""Order schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class OrderIntentCreate(BaseModel):
    strategy_id: str | None = None
    account_id: str | None = None
    symbol: str = Field(..., min_length=1)
    side: str = Field(..., pattern="^(buy|sell)$")
    order_type: str = Field(default="market", pattern="^(market|limit)$")
    quantity: float = Field(..., gt=0)
    price: float | None = None


class OrderCreate(BaseModel):
    intent_id: str | None = None
    strategy_id: str | None = None
    account_id: str | None = None
    symbol: str
    side: str
    order_type: str = "market"
    quantity: float
    price: float | None = None
    is_paper: bool = False


class OrderOut(BaseModel):
    id: str
    intent_id: str | None = None
    strategy_id: str | None = None
    account_id: str | None = None
    exchange_order_id: str | None = None
    symbol: str
    side: str
    order_type: str
    quantity: float
    price: float | None = None
    filled_quantity: float = 0
    avg_fill_price: float | None = None
    fee: float | None = None
    status: str
    error_message: str | None = None
    is_paper: bool = False
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}
