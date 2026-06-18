"""Position schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PositionOut(BaseModel):
    id: str
    account_id: str | None = None
    strategy_id: str | None = None
    symbol: str
    side: str
    quantity: float
    entry_price: float
    mark_price: float | None = None
    unrealized_pnl: float | None = None
    leverage: int = 1
    is_paper: bool = False
    opened_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}
