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
    """Schema for creating and submitting an order through the full pipeline."""
    intent_id: str | None = None
    strategy_id: str | None = None
    account_id: str | None = None
    symbol: str = Field(..., min_length=1)
    side: str = Field(..., pattern="^(buy|sell)$")
    order_type: str = Field(default="market", pattern="^(market|limit)$")
    quantity: float = Field(..., gt=0)
    price: float | None = None
    stop_price: float | None = None  # Stop-loss price
    take_profit_price: float | None = None  # Take-profit price
    is_paper: bool = True  # Default to paper for safety
    market_type: str = Field(default="spot", pattern="^(spot|futures|swap)$")
    leverage: int = Field(default=1, ge=1, le=125)
    time_in_force: str = Field(default="gtc", pattern="^(gtc|ioc|fok|post_only)$")


class BatchOrderItem(BaseModel):
    """Single order in a batch."""
    symbol: str = Field(..., min_length=1)
    side: str = Field(..., pattern="^(buy|sell)$")
    order_type: str = Field(default="limit", pattern="^(market|limit)$")
    quantity: float = Field(..., gt=0)
    price: float | None = None
    stop_price: float | None = None
    take_profit_price: float | None = None


class BatchOrderCreate(BaseModel):
    """Schema for submitting multiple orders at once."""
    account_id: str | None = None
    strategy_id: str | None = None
    is_paper: bool = True
    market_type: str = Field(default="spot", pattern="^(spot|futures|swap)$")
    leverage: int = Field(default=1, ge=1, le=125)
    orders: list[BatchOrderItem] = Field(..., min_length=1, max_length=50)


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
    stop_price: float | None = None
    take_profit_price: float | None = None
    filled_quantity: float = 0
    avg_fill_price: float | None = None
    fee: float | None = None
    status: str
    error_message: str | None = None
    is_paper: bool = False
    market_type: str = "spot"
    leverage: int = 1
    time_in_force: str = "gtc"
    retry_count: int = 0
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class OrderCancelResult(BaseModel):
    id: str
    status: str
    message: str | None = None


class BatchCancelRequest(BaseModel):
    """Schema for cancelling multiple orders."""
    order_ids: list[str] = Field(..., min_length=1, max_length=50)
    account_id: str | None = None


class BatchCancelResult(BaseModel):
    total: int
    cancelled: int
    failed: int
    results: list[OrderCancelResult]
